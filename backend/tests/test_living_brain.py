import unittest
import os
import sqlite3
import tempfile
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from pydantic import ValidationError

from backend.app import living_brain
from backend.app.living_brain import TaskStatusIn


class LivingBrainTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)

    def tearDown(self):
        if os.path.exists(self.path):
            os.unlink(self.path)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def test_task_execution_claim_rejects_second_concurrent_claim(self):
        with patch("backend.app.living_brain.connect", side_effect=self._connect):
            living_brain.init_brain_db()
            with self._connect() as db:
                db.execute(
                    "INSERT INTO agent_tasks(id, session_id, task, status, plan_json) "
                    "VALUES ('task-1', 'session-1', 'test', 'planned', '{}')"
                )
            with ThreadPoolExecutor(max_workers=8) as executor:
                claims = list(executor.map(
                    lambda _: living_brain.claim_task_execution("task-1", "session-1"),
                    range(8),
                ))
            self.assertEqual(sum(claim is not None for claim in claims), 1)

    def test_expired_task_execution_claim_can_be_recovered(self):
        with patch("backend.app.living_brain.connect", side_effect=self._connect):
            living_brain.init_brain_db()
            with self._connect() as db:
                db.execute(
                    "INSERT INTO agent_tasks(id, session_id, task, status, plan_json) "
                    "VALUES ('task-2', 'session-1', 'test', 'planned', '{}')"
                )
            first_claim = living_brain.claim_task_execution("task-2", "session-1")
            self.assertIsNotNone(first_claim)
            with self._connect() as db:
                db.execute(
                    "UPDATE agent_task_execution_claims SET lease_expires_at = '2000-01-01T00:00:00+00:00' "
                    "WHERE task_id = 'task-2'"
                )
            second_claim = living_brain.claim_task_execution("task-2", "session-1")
            self.assertIsNotNone(second_claim)
            self.assertNotEqual(first_claim, second_claim)

    def test_claim_renewal_and_release_are_fenced_by_token(self):
        with patch("backend.app.living_brain.connect", side_effect=self._connect):
            living_brain.init_brain_db()
            with self._connect() as db:
                db.execute(
                    "INSERT INTO agent_tasks(id, session_id, task, status, plan_json) "
                    "VALUES ('task-3', 'session-1', 'test', 'planned', '{}')"
                )
            owner = living_brain.claim_task_execution("task-3", "session-1")
            self.assertIsNotNone(owner)
            self.assertTrue(
                living_brain.renew_task_execution_claim("task-3", "session-1", owner)
            )
            with self._connect() as db:
                db.execute(
                    "UPDATE agent_task_execution_claims SET lease_expires_at = "
                    "'2000-01-01T00:00:00+00:00' WHERE task_id = 'task-3'"
                )
            successor = living_brain.claim_task_execution("task-3", "session-1")
            self.assertIsNotNone(successor)
            self.assertNotEqual(owner, successor)
            self.assertFalse(
                living_brain.renew_task_execution_claim("task-3", "session-1", owner)
            )
            living_brain.release_task_execution_claim("task-3", "session-1", owner)
            with self._connect() as db:
                current = db.execute(
                    "SELECT claim_token FROM agent_task_execution_claims WHERE task_id = 'task-3'"
                ).fetchone()
            self.assertEqual(current["claim_token"], successor)

    def test_existing_execution_claim_table_is_migrated(self):
        with patch("backend.app.living_brain.connect", side_effect=self._connect):
            with self._connect() as db:
                db.execute("""
                    CREATE TABLE agent_task_execution_claims (
                        task_id TEXT PRIMARY KEY,
                        session_id TEXT NOT NULL,
                        claimed_at TEXT NOT NULL,
                        lease_expires_at TEXT NOT NULL
                    )
                """)
            living_brain.init_brain_db()
            with self._connect() as db:
                columns = {
                    row["name"] for row in db.execute(
                        "PRAGMA table_info(agent_task_execution_claims)"
                    ).fetchall()
                }
            self.assertIn("claim_token", columns)

    def test_terminal_task_states_are_accepted(self):
        for status in ("completed", "failed", "cancelled"):
            self.assertEqual(TaskStatusIn(status=status).status, status)

    def test_non_terminal_or_unknown_states_are_rejected(self):
        for status in ("planned", "running", "deleted", "anything"):
            with self.assertRaises(ValidationError):
                TaskStatusIn(status=status)


if __name__ == "__main__":
    unittest.main()
