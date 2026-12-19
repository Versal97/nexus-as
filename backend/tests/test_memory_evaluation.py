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

    def test_run_history_and_status_are_account_scoped(self):
        user_a = {"type": "user", "user_id": "account-a"}
        user_b = {"type": "user", "user_id": "account-b"}
        result_a = {"status": "passed", "checks": {"session_isolation": True}}
        result_b = {"status": "failed", "checks": {"session_isolation": False}}
        evaluation._record_run(result_a, user_a)
        evaluation._record_run(result_b, user_b)

        history_a = evaluation._history_for_principal(user_a)
        history_b = evaluation._history_for_principal(user_b)
        self.assertEqual(history_a["count"], 1)
        self.assertEqual(history_a["items"][0]["result"]["status"], "passed")
        self.assertEqual(history_b["count"], 1)
        self.assertEqual(history_b["items"][0]["result"]["status"], "failed")
        self.assertEqual(evaluation._status_for_principal(user_a)["runs"], 1)
        self.assertEqual(evaluation._status_for_principal(user_b)["runs"], 1)
        self.assertEqual(
            evaluation._history_for_principal({"type": "service"})["count"], 2
        )

    def test_legacy_history_is_hidden_from_user_accounts_after_migration(self):
        legacy_db = sqlite3.connect(":memory:")
        legacy_db.row_factory = sqlite3.Row
        legacy_db.executescript("""
            CREATE TABLE memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL, content TEXT NOT NULL
            );
            CREATE TABLE memory_evaluation_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                status TEXT NOT NULL, checks_json TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            INSERT INTO memory_evaluation_runs(status, checks_json)
            VALUES ('passed', '{"legacy":true}');
        """)
        with patch.object(evaluation, "connect", return_value=legacy_db):
            evaluation.init_memory_evaluation_db()
            user_history = evaluation._history_for_principal(
                {"type": "user", "user_id": "account-a"}
            )
            service_history = evaluation._history_for_principal({"type": "service"})
        self.assertEqual(user_history["count"], 0)
        self.assertEqual(service_history["count"], 1)
        self.assertEqual(service_history["items"][0]["result"], {"legacy": True})
        legacy_db.close()

    def test_missing_memory_table_fails_without_cleanup_query(self):
        with self.connect() as db:
            db.execute("DROP TABLE memories")
        result = evaluation._run_probe()
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["checks"]["cleanup"])


if __name__ == "__main__":
    unittest.main()
