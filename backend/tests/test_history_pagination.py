import sqlite3
import unittest
from unittest.mock import patch

from backend.app.main import list_history


class HistoryPaginationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE chat_messages (
                id INTEGER PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                message_id TEXT NOT NULL,
                created_at TEXT
            );
            CREATE TABLE feedback (
                id INTEGER PRIMARY KEY,
                session_id TEXT NOT NULL,
                message_id TEXT NOT NULL
            );
            """
        )
        self.db.executemany(
            "INSERT INTO chat_messages(session_id, role, content, message_id, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                ("session-a", "user", f"message {index}", f"message-{index}", "2027-01-01")
                for index in range(1, 8)
            ],
        )
        self.db.execute(
            "INSERT INTO feedback(session_id, message_id) VALUES (?, ?)",
            ("session-a", "message-6"),
        )

    def tearDown(self):
        self.db.close()

    def test_history_pages_are_chronological_without_gaps_or_duplicates(self):
        with patch("backend.app.main.connect", return_value=self.db):
            first = list_history(session_id="session-a", limit=3)
            second = list_history(
                session_id="session-a", limit=3, before_id=first["next_before_id"],
            )
            third = list_history(
                session_id="session-a", limit=3, before_id=second["next_before_id"],
            )

        self.assertEqual(
            [item["message_id"] for item in first["items"]],
            ["message-5", "message-6", "message-7"],
        )
        self.assertTrue(first["has_more"])
        self.assertEqual(
            [item["message_id"] for item in second["items"]],
            ["message-2", "message-3", "message-4"],
        )
        self.assertTrue(second["has_more"])
        self.assertEqual(
            [item["message_id"] for item in third["items"]],
            ["message-1"],
        )
        self.assertFalse(third["has_more"])
        combined = [
            item["message_id"]
            for page in (first, second, third)
            for item in page["items"]
        ]
        self.assertEqual(combined, [f"message-{index}" for index in range(1, 8)])
        self.assertTrue(first["items"][1]["feedback_submitted"])
        self.assertNotIn("_cursor_id", first["items"][0])

    def test_history_pagination_is_scoped_to_requested_session(self):
        self.db.execute(
            "INSERT INTO chat_messages(session_id, role, content, message_id, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            ("session-b", "user", "private other session", "other-1", "2027-01-01"),
        )
        with patch("backend.app.main.connect", return_value=self.db):
            result = list_history(session_id="session-a", limit=200)
        self.assertEqual(len(result["items"]), 7)
        self.assertNotIn("other-1", [item["message_id"] for item in result["items"]])

    def test_history_page_limit_is_bounded_by_fastapi_query_contract(self):
        from fastapi import Query

        limit_default = list_history.__defaults__
        self.assertTrue(any(isinstance(value, Query) for value in limit_default or ()))


if __name__ == "__main__":
    unittest.main()
