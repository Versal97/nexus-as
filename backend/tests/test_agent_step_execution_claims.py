import os
import sqlite3
import time
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import living_brain
from backend.app.living_brain import TaskStatusIn, update_task_status


class AgentStepExecutionClaimTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)

        def connect():
            db = sqlite3.connect(self.path, timeout=10)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout = 10000")
            return db

        self.connect_patch = patch.object(living_brain, "connect", side_effect=connect)
        self.connect_patch.start()
        living_brain.init_brain_db()
        with connect() as db:
            db.execute(
                "INSERT INTO agent_tasks(id, session_id, task, status, plan_json) "
                "VALUES (?, ?, ?, 'planned', '{}')",
                ("task-1", "session-1", "Test individual step claims"),
            )

    def tearDown(self):
        self.connect_patch.stop()
        os.unlink(self.path)

    def test_task_cancellation_and_step_claim_are_serialized(self):
        barrier = Barrier(2)
        now = int(time.time())

        def claim():
            barrier.wait()
            try:
                return ("claimed", living_brain.claim_step_execution(
                    "task-1", "session-1", 9, now=now
                ))
            except HTTPException as exc:
                return ("claim_rejected", exc.status_code)

        def cancel():
            barrier.wait()
            try:
                return ("cancelled", update_task_status(
                    "task-1", TaskStatusIn(status="cancelled"), "session-1"
                ))
            except HTTPException as exc:
                return ("cancel_rejected", exc.status_code)

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(lambda fn: fn(), (claim, cancel)))

        labels = {item[0] for item in outcomes}
        self.assertIn(
            labels,
            (
                {"claimed", "cancel_rejected"},
                {"claim_rejected", "cancelled"},
            ),
        )
        with sqlite3.connect(self.path) as db:
            task_status = db.execute(
                "SELECT status FROM agent_tasks WHERE id = 'task-1'"
            ).fetchone()[0]
            active_claims = db.execute(
                "SELECT COUNT(*) FROM agent_step_execution_claims "
                "WHERE task_id = 'task-1' AND lease_expires_at > ?",
                (now,),
            ).fetchone()[0]
        self.assertFalse(task_status == "cancelled" and active_claims > 0)

    def test_only_one_concurrent_request_can_claim_a_step(self):
        barrier = Barrier(2)

        def claim():
            barrier.wait()
            return living_brain.claim_step_execution("task-1", "session-1", 1, now=100)

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: claim(), range(2)))

        tokens = [value for value in results if value]
        self.assertEqual(len(tokens), 1)
        self.assertEqual(results.count(None), 1)
        with sqlite3.connect(self.path) as db:
            count = db.execute(
                "SELECT COUNT(*) FROM agent_step_execution_claims "
                "WHERE task_id = ? AND step_number = ?",
                ("task-1", 1),
            ).fetchone()[0]
        self.assertEqual(count, 1)


    def test_claim_retries_transient_database_writer_contention(self):
        calls = {"count": 0}
        def original_connect():
            connection = sqlite3.connect(self.path, timeout=10)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA busy_timeout = 10000")
            return connection

        class BusyOnceConnection:
            def __init__(self, connection, fail_first):
                self.connection = connection
                self.fail_first = fail_first

            def __enter__(self):
                self.connection.__enter__()
                return self

            def __exit__(self, *args):
                return self.connection.__exit__(*args)

            def execute(self, sql, *args):
                if self.fail_first and sql == "BEGIN IMMEDIATE":
                    self.fail_first = False
                    raise sqlite3.OperationalError("database is locked")
                return self.connection.execute(sql, *args)

        def connect_factory():
            calls["count"] += 1
            return BusyOnceConnection(original_connect(), calls["count"] == 1)

        token = living_brain.claim_step_execution(
            "task-1", "session-1", 3, now=100, connect_factory=connect_factory,
        )
        self.assertTrue(token)
        self.assertEqual(calls["count"], 1)
        with original_connect() as db:
            row = db.execute(
                "SELECT claim_token FROM agent_step_execution_claims "
                "WHERE task_id = ? AND session_id = ? AND step_number = ?",
                ("task-1", "session-1", 3),
            ).fetchone()
        self.assertEqual(row["claim_token"], token)

    def test_expired_claim_can_be_reclaimed_and_stale_release_is_fenced(self):
        first = living_brain.claim_step_execution(
            "task-1", "session-1", 2, now=100, lease_seconds=60
        )
        second = living_brain.claim_step_execution(
            "task-1", "session-1", 2, now=200, lease_seconds=60
        )
        self.assertNotEqual(first, second)
        living_brain.release_step_execution_claim("task-1", "session-1", 2, first)
        with sqlite3.connect(self.path) as db:
            row = db.execute(
                "SELECT claim_token FROM agent_step_execution_claims "
                "WHERE task_id = ? AND step_number = ?",
                ("task-1", 2),
            ).fetchone()
        self.assertEqual(row[0], second)
        living_brain.release_step_execution_claim("task-1", "session-1", 2, second)
        with sqlite3.connect(self.path) as db:
            count = db.execute(
                "SELECT COUNT(*) FROM agent_step_execution_claims WHERE task_id = ?",
                ("task-1",),
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_newer_failure_allows_retry_after_older_success(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO agent_step_runs "
                "(id, task_id, session_id, step_number, capability, status, result) "
                "VALUES (?, ?, ?, ?, ?, 'completed', ?)",
                ("run-old", "task-1", "session-1", 8, "research", "older success"),
            )
            db.execute(
                "INSERT INTO agent_step_runs "
                "(id, task_id, session_id, step_number, capability, status, result) "
                "VALUES (?, ?, ?, ?, ?, 'failed', ?)",
                ("run-new", "task-1", "session-1", 8, "research", "newer failure"),
            )
        token = living_brain.claim_step_execution("task-1", "session-1", 8, now=100)
        self.assertTrue(token)

    def test_successfully_completed_step_cannot_be_claimed_again(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO agent_step_runs "
                "(id, task_id, session_id, step_number, capability, status, result) "
                "VALUES (?, ?, ?, ?, ?, 'completed', ?)",
                ("run-1", "task-1", "session-1", 3, "research", "verified result"),
            )
        with self.assertRaises(HTTPException) as raised:
            living_brain.claim_step_execution("task-1", "session-1", 3, now=100)
        self.assertEqual(raised.exception.status_code, 409)

    def test_step_result_write_requires_current_claim_generation(self):
        token = living_brain.claim_step_execution(
            "task-1", "session-1", 4, now=100, lease_seconds=60
        )
        run_id = living_brain.save_step_run(
            "task-1", "session-1", 4, "research", "running",
            claim_token=token, now=120,
        )
        living_brain.update_step_run(
            run_id, "completed", "verified",
            task_id="task-1", session_id="session-1", step_number=4,
            claim_token=token, now=120,
        )
        with sqlite3.connect(self.path) as db:
            row = db.execute(
                "SELECT status, result FROM agent_step_runs WHERE id = ?",
                (run_id,),
            ).fetchone()
        self.assertEqual(row, ("completed", "verified"))

    def test_expired_worker_cannot_create_step_run_record(self):
        token = living_brain.claim_step_execution(
            "task-1", "session-1", 7, now=100, lease_seconds=60
        )
        with self.assertRaises(HTTPException) as raised:
            living_brain.save_step_run(
                "task-1", "session-1", 7, "research", "running",
                claim_token=token, now=160,
            )
        self.assertEqual(raised.exception.status_code, 409)
        with sqlite3.connect(self.path) as db:
            count = db.execute(
                "SELECT COUNT(*) FROM agent_step_runs WHERE task_id = ? AND step_number = ?",
                ("task-1", 7),
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_worker_cannot_write_after_lease_expires_without_reclaim(self):
        token = living_brain.claim_step_execution(
            "task-1", "session-1", 6, now=100, lease_seconds=60
        )
        run_id = living_brain.save_step_run(
            "task-1", "session-1", 6, "research", "running",
            claim_token=token, now=120,
        )
        with self.assertRaises(HTTPException) as raised:
            living_brain.update_step_run(
                run_id, "completed", "late result",
                task_id="task-1", session_id="session-1", step_number=6,
                claim_token=token, now=160,
            )
        self.assertEqual(raised.exception.status_code, 409)
        with sqlite3.connect(self.path) as db:
            row = db.execute(
                "SELECT status, result FROM agent_step_runs WHERE id = ?",
                (run_id,),
            ).fetchone()
        self.assertEqual(row, ("running", ""))

    def test_expired_worker_cannot_write_after_claim_is_replaced(self):
        stale_token = living_brain.claim_step_execution(
            "task-1", "session-1", 5, now=100, lease_seconds=60
        )
        run_id = living_brain.save_step_run(
            "task-1", "session-1", 5, "research", "running",
            claim_token=stale_token, now=120,
        )
        current_token = living_brain.claim_step_execution(
            "task-1", "session-1", 5, now=200, lease_seconds=60
        )
        self.assertNotEqual(stale_token, current_token)
        with self.assertRaises(HTTPException) as raised:
            living_brain.update_step_run(
                run_id, "completed", "stale result",
                task_id="task-1", session_id="session-1", step_number=5,
                claim_token=stale_token, now=250,
            )
        self.assertEqual(raised.exception.status_code, 409)
        living_brain.update_step_run(
            run_id, "completed", "current result",
            task_id="task-1", session_id="session-1", step_number=5,
            claim_token=current_token, now=250,
        )
        with sqlite3.connect(self.path) as db:
            row = db.execute(
                "SELECT status, result FROM agent_step_runs WHERE id = ?",
                (run_id,),
            ).fetchone()
        self.assertEqual(row, ("completed", "current result"))

    def test_closed_or_foreign_task_cannot_be_claimed(self):
        with self.assertRaises(HTTPException) as missing:
            living_brain.claim_step_execution("task-1", "other-session", 1, now=100)
        self.assertEqual(missing.exception.status_code, 404)
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE agent_tasks SET status = 'completed' WHERE id = 'task-1'")
        with self.assertRaises(HTTPException) as closed:
            living_brain.claim_step_execution("task-1", "session-1", 1, now=100)
        self.assertEqual(closed.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()