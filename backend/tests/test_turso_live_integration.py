"""Opt-in live integration checks for the Turso serverless DB-API driver.

These tests are skipped unless a dedicated test database is explicitly selected.
Never point these variables at the production database.
"""
import os
import unittest
import uuid
from urllib.parse import urlsplit


ACK = "I_AM_USING_A_DEDICATED_TEST_DATABASE"
DATABASE_URL = os.getenv("VERSAL_TURSO_TEST_DATABASE_URL", "").strip()
AUTH_TOKEN = os.getenv("VERSAL_TURSO_TEST_AUTH_TOKEN", "").strip()
ENABLED = os.getenv("VERSAL_TURSO_INTEGRATION", "").strip() == "1"
ACKNOWLEDGED = os.getenv("VERSAL_TURSO_TEST_DATABASE_ACK", "").strip() == ACK
HOST = (urlsplit(DATABASE_URL).hostname or "").lower()
ISOLATED_HOST = any(marker in HOST for marker in ("test", "staging", "sandbox", "ci"))


@unittest.skipUnless(
    ENABLED and DATABASE_URL and AUTH_TOKEN and ACKNOWLEDGED and ISOLATED_HOST,
    "requires explicit opt-in, test-only credentials, and a database hostname marked test/staging/sandbox/ci",
)
class TursoLiveDriverIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import turso_serverless

        cls.connection = turso_serverless.connect(
            DATABASE_URL,
            auth_token=AUTH_TOKEN,
        )
        cls.connection.row_factory = turso_serverless.Row
        cls.table = "versal_turso_it_" + uuid.uuid4().hex
        cls.connection.execute(
            f"CREATE TABLE {cls.table} ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "created_at TEXT NOT NULL, payload TEXT NOT NULL)"
        )

    @classmethod
    def tearDownClass(cls):
        connection = getattr(cls, "connection", None)
        if connection is not None:
            try:
                connection.execute(f"DROP TABLE IF EXISTS {cls.table}")
            finally:
                connection.close()

    def test_driver_supports_basic_sql_and_rowid_ordering(self):
        db = self.connection
        db.execute(
            f"INSERT INTO {self.table}(created_at, payload) VALUES (?, ?)",
            ("2027-01-02T00:00:00Z", "first"),
        )
        db.execute(
            f"INSERT INTO {self.table}(created_at, payload) VALUES (?, ?)",
            ("2027-01-02T00:00:00Z", "second"),
        )
        rows = db.execute(
            f"SELECT payload FROM {self.table} ORDER BY created_at, rowid"
        ).fetchall()
        self.assertEqual([row["payload"] for row in rows], ["first", "second"])

    def test_explicit_transaction_rollback_is_effective(self):
        db = self.connection
        db.execute("BEGIN")
        db.execute(
            f"INSERT INTO {self.table}(created_at, payload) VALUES (?, ?)",
            ("2027-01-02T00:00:01Z", "must-rollback"),
        )
        db.rollback()
        count = db.execute(
            f"SELECT COUNT(*) AS count FROM {self.table} WHERE payload = ?",
            ("must-rollback",),
        ).fetchone()["count"]
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
