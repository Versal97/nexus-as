import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import self_learning as learning


class SelfLearningTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(learning, "connect", self.connect)
        self.patch_connect.start()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE memories (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, content TEXT NOT NULL)"
            )
        learning.init_learning_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def add_proposal(self, session_id="session-a"):
        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO learning_proposals(session_id, content) VALUES (?, ?)",
                (session_id, "Пользователь предпочитает пошаговые инструкции."),
            )
            return cursor.lastrowid

    def test_approval_is_limited_to_originating_session(self):
        proposal_id = self.add_proposal()
        with self.assertRaises(HTTPException) as raised:
            learning.approve_proposal(
                proposal_id, learning.ProposalActionIn(session_id="session-b")
            )
        self.assertEqual(raised.exception.status_code, 404)
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

    def test_approved_knowledge_stays_in_same_session(self):
        proposal_id = self.add_proposal()
        result = learning.approve_proposal(
            proposal_id, learning.ProposalActionIn(session_id="session-a")
        )
        self.assertTrue(result["approved"])
        with self.connect() as db:
            row = db.execute("SELECT session_id, content FROM memories").fetchone()
            self.assertEqual(row["session_id"], "session-a")
            self.assertIn("пошаговые", row["content"])
            status = db.execute(
                "SELECT status FROM learning_proposals WHERE id = ?", (proposal_id,)
            ).fetchone()["status"]
            self.assertEqual(status, "approved")

    def test_proposal_cannot_be_approved_twice(self):
        proposal_id = self.add_proposal()
        body = learning.ProposalActionIn(session_id="session-a")
        learning.approve_proposal(proposal_id, body)
        with self.assertRaises(HTTPException) as raised:
            learning.approve_proposal(proposal_id, body)
        self.assertEqual(raised.exception.status_code, 404)

    def test_reject_is_session_scoped(self):
        proposal_id = self.add_proposal()
        result = learning.reject_proposal(
            proposal_id, learning.ProposalActionIn(session_id="session-a")
        )
        self.assertTrue(result["rejected"])
        with self.connect() as db:
            status = db.execute(
                "SELECT status FROM learning_proposals WHERE id = ?", (proposal_id,)
            ).fetchone()["status"]
        self.assertEqual(status, "rejected")


    def test_schedule_is_disabled_by_default_and_can_be_enabled(self):
        default = learning.get_schedule("session-a")
        self.assertFalse(default["enabled"])
        saved = learning.update_schedule(
            learning.ScheduleIn(session_id="session-a", enabled=True, interval_hours=72)
        )
        self.assertTrue(saved["enabled"])
        self.assertEqual(saved["interval_hours"], 72)

    def test_schedule_rejects_intervals_outside_allowed_values(self):
        with self.assertRaises(Exception):
            learning.ScheduleIn(session_id="session-a", enabled=True, interval_hours=12)

    def test_reflection_requires_a_plain_json_array(self):
        self.assertEqual(learning._parse_proposals('[{"content":"ok"}]')[0]["content"], "ok")
        with self.assertRaises(ValueError):
            learning._parse_proposals('Result: [{"content":"ok"}]')

    def test_obvious_credentials_are_rejected(self):
        self.assertTrue(learning._contains_sensitive_data("api_key=secret-value"))
        self.assertFalse(learning._contains_sensitive_data("Предпочитает короткие ответы."))


if __name__ == "__main__":
    unittest.main()
