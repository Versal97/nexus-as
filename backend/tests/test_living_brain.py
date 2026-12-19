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
            self.assertEqual(sum(claims), 1)

    def test_expired_task_execution_claim_can_be_recovered(self):
        with patch("backend.app.living_brain.connect", side_effect=self._connect):
            living_brain.init_brain_db()
            with self._connect() as db:
                db.execute(
                    "INSERT INTO agent_tasks(id, session_id, task, status, plan_json) "
                    "VALUES ('task-2', 'session-1', 'test', 'planned', '{}')"
                )
            self.assertTrue(living_brain.claim_task_execution("task-2", "session-1"))
            with self._connect() as db:
                db.execute(
                    "UPDATE agent_task_execution_claims SET lease_expires_at = '2000-01-01T00:00:00+00:00' "
                    "WHERE task_id = 'task-2'"
                )
            self.assertTrue(living_brain.claim_task_execution("task-2", "session-1"))

    def test_terminal_task_states_are_accepted(self):
        for status in ("completed", "failed", "cancelled"):
            self.assertEqual(TaskStatusIn(status=status).status, status)

    def test_non_terminal_or_unknown_states_are_rejected(self):
        for status in ("planned", "running", "deleted", "anything"):
            with self.assertRaises(ValidationError):
                TaskStatusIn(status=status)


if __name__ == "__main__":
    unittest.main()
