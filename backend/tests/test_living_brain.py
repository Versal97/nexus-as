import sqlite3
import time
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app import living_brain
from backend.app.living_brain import TaskStatusIn


class LivingBrainTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE agent_tasks (
                id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
                status TEXT NOT NULL, updated_at TEXT
            );
            CREATE TABLE agent_step_execution_claims (
                task_id TEXT NOT NULL, session_id TEXT NOT NULL,
                step_number INTEGER NOT NULL, lease_expires_at INTEGER NOT NULL,
                PRIMARY KEY(task_id, step_number)
            );
            INSERT INTO agent_tasks(id, session_id, status)
            VALUES ('task-1', 'session-1', 'planned');
        """)

    def tearDown(self):
        self.db.close()

    def update_status(self, status):
        with patch.object(living_brain, "connect", return_value=self.db):
            return living_brain.update_task_status(
                "task-1", TaskStatusIn(status=status), "session-1"
            )

    def test_terminal_task_states_are_accepted(self):
        for status in ("completed", "failed", "cancelled"):
            self.assertEqual(TaskStatusIn(status=status).status, status)

    def test_non_terminal_or_unknown_states_are_rejected(self):
        for status in ("planned", "running", "deleted", "anything"):
            with self.assertRaises(ValidationError):
                TaskStatusIn(status=status)

    def test_manual_completion_is_rejected_without_ledger_finalization(self):
        with self.assertRaises(HTTPException) as raised:
            self.update_status("completed")
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(
            self.db.execute("SELECT status FROM agent_tasks WHERE id='task-1'").fetchone()["status"],
            "planned",
        )

    def test_cancellation_is_rejected_while_step_claim_is_active(self):
        self.db.execute(
            "INSERT INTO agent_step_execution_claims "
            "(task_id, session_id, step_number, lease_expires_at) VALUES (?, ?, ?, ?)",
            ("task-1", "session-1", 1, int(time.time()) + 600),
        )
        self.db.commit()
        with self.assertRaises(HTTPException) as raised:
            self.update_status("cancelled")
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(
            self.db.execute("SELECT status FROM agent_tasks WHERE id='task-1'").fetchone()["status"],
            "planned",
        )

    def test_failure_status_is_allowed_when_no_claim_is_active(self):
        result = self.update_status("failed")
        self.assertTrue(result["updated"])
        self.assertEqual(
            self.db.execute("SELECT status FROM agent_tasks WHERE id='task-1'").fetchone()["status"],
            "failed",
        )


if __name__ == "__main__":
    unittest.main()
