import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import main


class HistorySearchSessionIsolationTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.connect_patch = patch.object(main, "connect", self.connect)
        self.connect_patch.start()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE memories ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, "
                "content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)"
            )
            db.execute(
                "CREATE TABLE chat_messages ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, role TEXT NOT NULL, "
                "content TEXT NOT NULL, created_at TEXT)"
            )
            db.executemany(
                "INSERT INTO chat_messages(session_id, role, content, created_at) "
                "VALUES (?, ?, ?, ?)",
                [
                    ("session-a", "user", "Общий секрет из первой сессии", "2026-01-01"),
                    ("session-b", "user", "Общий секрет из другой сессии", "2026-01-02"),
                    ("session-a", "assistant", "Ещё один общий результат", "2026-01-03"),
                ],
            )

    def tearDown(self):
        self.connect_patch.stop()
        os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def test_search_returns_only_messages_from_requested_session(self):
        result = main.search_history(q="общий", session_id="session-a")
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(
            {item["session_id"] for item in result["items"]},
            {"session-a"},
        )
        self.assertTrue(all("другой сессии" not in item["content"] for item in result["items"]))

    def test_search_does_not_return_other_session_when_no_local_match(self):
        result = main.search_history(q="секрет", session_id="session-c")
        self.assertEqual(result["items"], [])


    def test_add_memory_rejects_whitespace_only_content(self):
        with self.assertRaises(HTTPException) as raised:
            main.add_memory(main.MemoryIn(session_id="session-a", content="   "))
        self.assertEqual(raised.exception.status_code, 422)
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

    def test_add_memory_trims_valid_content_before_persisting(self):
        result = main.add_memory(main.MemoryIn(session_id="session-a", content="  useful memory  "))
        self.assertTrue(result["saved"])
        with self.connect() as db:
            row = db.execute("SELECT session_id, content FROM memories").fetchone()
        self.assertEqual((row["session_id"], row["content"]), ("session-a", "useful memory"))



if __name__ == "__main__":
    unittest.main()
