import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app.main import export_database_backup


class BackupEndpointTests(unittest.TestCase):
    def test_exports_turso_snapshot_with_schema_and_data(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = os.path.join(directory, "turso-source.sqlite3")
            with sqlite3.connect(database_path) as db:
                db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, content TEXT)")
                db.execute("CREATE INDEX memories_content_idx ON memories(content)")
                db.execute("INSERT INTO memories(content) VALUES ('cloud-backup-check')")
                db.execute(
                    "CREATE VIEW memory_contents AS SELECT content FROM memories"
                )

            def connect_remote_fixture():
                db = sqlite3.connect(database_path)
                db.row_factory = sqlite3.Row
                return db

            with (
                patch("backend.app.main.using_turso", return_value=True),
                patch("backend.app.main.connect", side_effect=connect_remote_fixture),
            ):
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
                    "cloud-backup-check",
                )
                self.assertEqual(
                    restored.execute(
                        "SELECT content FROM memory_contents"
                    ).fetchone()[0],
                    "cloud-backup-check",
                )
                self.assertIsNotNone(
                    restored.execute(
                        "SELECT name FROM sqlite_master "
                        "WHERE type='index' AND name='memories_content_idx'"
                    ).fetchone()
                )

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
