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
                self.exit_args = None
                self.closed = False

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                self.exit_args = (exc_type, exc_value, traceback)
                return False

            def close(self):
                self.closed = True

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
            self.assertIs(connection._connection, driver.connection)
            self.assertEqual(driver.args, ("libsql://example.turso.io", "test-token"))
            self.assertIs(connection.row_factory, driver.Row)
            with connection as managed:
                self.assertIs(managed, connection)
            self.assertTrue(driver.connection.closed)
            self.assertEqual(driver.connection.exit_args, (None, None, None))

    def test_database_context_rolls_back_and_closes_after_body_error(self):
        class FakeConnection:
            def __init__(self):
                self.exit_args = None
                self.closed = False

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                self.exit_args = (exc_type, exc_value, traceback)
                return False

            def close(self):
                self.closed = True

        raw = FakeConnection()
        managed = db._ManagedConnection(raw)
        error = ValueError("expected")
        with self.assertRaisesRegex(ValueError, "expected"):
            with managed:
                raise error
        self.assertIs(raw.exit_args[0], ValueError)
        self.assertIs(raw.exit_args[1], error)
        self.assertTrue(raw.closed)

    def test_partial_turso_configuration_fails_closed(self):
        with patch.object(db, "TURSO_DATABASE_URL", "libsql://example.turso.io"), patch.object(
            db, "TURSO_AUTH_TOKEN", ""
        ):
            with self.assertRaisesRegex(RuntimeError, "Both TURSO_DATABASE_URL"):
                db.connect()


if __name__ == "__main__":
    unittest.main()
