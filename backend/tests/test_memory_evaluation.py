import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import memory_evaluation as evaluation


class MemoryEvaluationTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(evaluation, "connect", self.connect)
        self.patch_connect.start()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE memories (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, content TEXT NOT NULL, "
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
            )
        evaluation.init_memory_evaluation_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def test_probe_checks_isolation_order_and_cleanup(self):
        result = evaluation._run_probe()
        self.assertEqual(result["status"], "passed")
        self.assertTrue(all(result["checks"].values()))
        self.assertFalse(result["user_memory_read"])
        self.assertFalse(result["user_memory_modified"])
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

    def test_probe_preserves_existing_user_memory(self):
        with self.connect() as db:
            db.execute(
                "INSERT INTO memories(session_id, content) VALUES (?, ?)",
                ("real-session", "keep-this"),
            )
        result = evaluation._run_probe()
        self.assertEqual(result["status"], "passed")
        with self.connect() as db:
            rows = db.execute("SELECT session_id, content FROM memories").fetchall()
        self.assertEqual(
            [(row["session_id"], row["content"]) for row in rows],
            [("real-session", "keep-this")],
        )

    def test_missing_memory_table_fails_without_cleanup_query(self):
        with self.connect() as db:
            db.execute("DROP TABLE memories")
        result = evaluation._run_probe()
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["checks"]["cleanup"])


if __name__ == "__main__":
    unittest.main()
