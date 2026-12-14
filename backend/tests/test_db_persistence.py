import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import db


class DatabaseDurabilityTests(unittest.TestCase):
    def test_connections_apply_busy_timeout_and_foreign_keys(self):
        handle, path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        try:
            with patch.object(db, "DB_PATH", path):
                with db.connect() as connection:
                    self.assertEqual(
                        connection.execute("PRAGMA busy_timeout").fetchone()[0],
                        30000,
                    )
                    self.assertEqual(
                        connection.execute("PRAGMA foreign_keys").fetchone()[0],
                        1,
                    )
                    self.assertEqual(
                        connection.execute("PRAGMA synchronous").fetchone()[0],
                        2,
                    )
                db.init_db()
                with db.connect() as connection:
                    mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
                    self.assertEqual(mode.lower(), "wal")
        finally:
            for suffix in ("", "-wal", "-shm"):
                try:
                    os.remove(path + suffix)
                except FileNotFoundError:
                    pass


if __name__ == "__main__":
    unittest.main()
