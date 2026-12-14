import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app.main import export_database_backup


class BackupEndpointTests(unittest.TestCase):
    def test_exports_consistent_sqlite_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = os.path.join(directory, "source.sqlite3")
            with sqlite3.connect(database_path) as db:
                db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, content TEXT)")
                db.execute("INSERT INTO memories(content) VALUES ('backup-check')")

            with patch("backend.app.main.DB_PATH", database_path):
                response = export_database_backup()

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.media_type, "application/vnd.sqlite3")
            with sqlite3.connect(":memory:") as restored:
                restored.deserialize(response.body)
                self.assertEqual(
                    restored.execute("PRAGMA integrity_check").fetchone()[0],
                    "ok",
                )
                self.assertEqual(
                    restored.execute("SELECT content FROM memories").fetchone()[0],
                    "backup-check",
                )


if __name__ == "__main__":
    unittest.main()
