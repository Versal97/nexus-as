import os
import sqlite3
import tempfile
import sys
import types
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

    def test_turso_backend_uses_remote_dbapi_driver(self):
        class FakeConnection:
            def __init__(self):
                self.row_factory = None

        class FakeDriver(types.ModuleType):
            Row = object

            def connect(self, url, auth_token):
                self.args = (url, auth_token)
                self.connection = FakeConnection()
                return self.connection

        driver = FakeDriver("turso_serverless")
        with patch.object(db, "TURSO_DATABASE_URL", "libsql://example.turso.io"), patch.object(
            db, "TURSO_AUTH_TOKEN", "test-token"
        ), patch.dict(sys.modules, {"turso_serverless": driver}):
            connection = db.connect()
            self.assertIs(connection, driver.connection)
            self.assertEqual(driver.args, ("libsql://example.turso.io", "test-token"))
            self.assertIs(connection.row_factory, driver.Row)

    def test_partial_turso_configuration_fails_closed(self):
        with patch.object(db, "TURSO_DATABASE_URL", "libsql://example.turso.io"), patch.object(
            db, "TURSO_AUTH_TOKEN", ""
        ):
            with self.assertRaisesRegex(RuntimeError, "Both TURSO_DATABASE_URL"):
                db.connect()


if __name__ == "__main__":
    unittest.main()
