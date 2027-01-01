import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import main


class LegacyMemoryPaginationTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)

        def connect():
            db = sqlite3.connect(self.path)
            db.row_factory = sqlite3.Row
            return db

        self.connect_patch = patch.object(main, "connect", side_effect=connect)
        self.connect_patch.start()
        with connect() as db:
            db.execute(
                "CREATE TABLE memories ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, content TEXT NOT NULL, "
                "created_at TEXT DEFAULT CURRENT_TIMESTAMP)"
            )
            db.executemany(
                "INSERT INTO memories(session_id, content) VALUES (?, ?)",
                [("session-a", f"memory-{i}") for i in range(205)]
                + [("session-b", f"other-{i}") for i in range(3)],
            )

    def tearDown(self):
        self.connect_patch.stop()
        os.unlink(self.path)

    def test_cursor_pages_cover_all_records_without_duplicates_or_gaps(self):
        collected = []
        before_id = None
        while True:
            page = main.list_memory(
                session_id="session-a", limit=50, before_id=before_id
            )
            collected.extend(item["id"] for item in page["items"])
            if not page["has_more"]:
                self.assertIsNone(page["next_before_id"])
                break
            before_id = page["next_before_id"]
            self.assertIsNotNone(before_id)

        expected = list(range(205, 0, -1))
        self.assertEqual(collected, expected)
        self.assertEqual(len(collected), len(set(collected)))

    def test_cursor_is_scoped_to_requested_session(self):
        first = main.list_memory(session_id="session-a", limit=20, before_id=None)
        cursor = first["next_before_id"]
        second = main.list_memory(
            session_id="session-b", limit=20, before_id=cursor
        )
        self.assertEqual(len(second["items"]), 3)
        self.assertTrue(all(item["content"].startswith("other-") for item in second["items"]))
        self.assertFalse(second["has_more"])

    def test_legacy_response_items_remain_available(self):
        page = main.list_memory(session_id="session-a", limit=10, before_id=None)
        self.assertEqual(len(page["items"]), 10)
        self.assertTrue({"id", "content", "created_at"}.issubset(page["items"][0]))
        self.assertTrue(page["has_more"])
        self.assertEqual(page["next_before_id"], page["items"][-1]["id"])

    def test_empty_session_returns_empty_terminal_page(self):
        page = main.list_memory(session_id="missing-session", limit=100, before_id=None)
        self.assertEqual(page["items"], [])
        self.assertFalse(page["has_more"])
        self.assertIsNone(page["next_before_id"])


if __name__ == "__main__":
    unittest.main()
