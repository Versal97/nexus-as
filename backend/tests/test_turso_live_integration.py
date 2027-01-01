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
        suffix = uuid.uuid4().hex
        cls.table = "versal_turso_it_" + suffix
        cls.claims_table = "versal_turso_claims_it_" + suffix
        cls.runs_table = "versal_turso_runs_it_" + suffix
        cls.connection.execute(
            f"CREATE TABLE {cls.table} ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "created_at TEXT NOT NULL, payload TEXT NOT NULL)"
        )
        cls.connection.execute(
            f"CREATE TABLE {cls.claims_table} ("
            "task_id TEXT NOT NULL, session_id TEXT NOT NULL, "
            "step_number INTEGER NOT NULL, claim_token TEXT NOT NULL, "
            "lease_expires_at INTEGER NOT NULL, "
            "PRIMARY KEY(task_id, step_number))"
        )
        cls.connection.execute(
            f"CREATE TABLE {cls.runs_table} ("
            "id TEXT PRIMARY KEY, task_id TEXT NOT NULL, session_id TEXT NOT NULL, "
            "step_number INTEGER NOT NULL, status TEXT NOT NULL, result TEXT NOT NULL)"
        )

    @classmethod
    def tearDownClass(cls):
        connection = getattr(cls, "connection", None)
        if connection is not None:
            try:
                for attribute in ("runs_table", "claims_table", "table"):
                    table = getattr(cls, attribute, None)
                    if table:
                        connection.execute(f"DROP TABLE IF EXISTS {table}")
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

    def test_fenced_insert_and_update_report_affected_row_counts(self):
        """The production claim fence relies on DB-API cursor.rowcount == 1."""
        db = self.connection
        db.execute(
            f"INSERT INTO {self.claims_table} "
            "(task_id, session_id, step_number, claim_token, lease_expires_at) "
            "VALUES (?, ?, ?, ?, ?)",
            ("task", "session", 1, "current-token", 500),
        )
        inserted = db.execute(
            f"INSERT INTO {self.runs_table} "
            "(id, task_id, session_id, step_number, status, result) "
            "SELECT ?, ?, ?, ?, ?, ? WHERE EXISTS ("
            f"SELECT 1 FROM {self.claims_table} "
            "WHERE task_id = ? AND session_id = ? AND step_number = ? "
            "AND claim_token = ? AND lease_expires_at > ?)",
            (
                "run-1", "task", "session", 1, "running", "",
                "task", "session", 1, "current-token", 400,
            ),
        )
        self.assertEqual(inserted.rowcount, 1)

        updated = db.execute(
            f"UPDATE {self.runs_table} SET status = ?, result = ? "
            "WHERE id = ? AND task_id = ? AND session_id = ? AND step_number = ? "
            "AND EXISTS ("
            f"SELECT 1 FROM {self.claims_table} "
            "WHERE task_id = ? AND session_id = ? AND step_number = ? "
            "AND claim_token = ? AND lease_expires_at > ?)",
            (
                "completed", "verified", "run-1", "task", "session", 1,
                "task", "session", 1, "current-token", 400,
            ),
        )
        self.assertEqual(updated.rowcount, 1)

        rejected = db.execute(
            f"UPDATE {self.runs_table} SET status = ?, result = ? "
            "WHERE id = ? AND task_id = ? AND session_id = ? AND step_number = ? "
            "AND EXISTS ("
            f"SELECT 1 FROM {self.claims_table} "
            "WHERE task_id = ? AND session_id = ? AND step_number = ? "
            "AND claim_token = ? AND lease_expires_at > ?)",
            (
                "completed", "stale", "run-1", "task", "session", 1,
                "task", "session", 1, "stale-token", 400,
            ),
        )
        self.assertEqual(rejected.rowcount, 0)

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
