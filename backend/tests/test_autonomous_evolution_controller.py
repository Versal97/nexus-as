import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import autonomous_evolution as autonomy


class AutonomousEvolutionControllerTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(autonomy, "connect", self.connect)
        self.patch_connect.start()
        with self.connect() as db:
            db.execute("""
                CREATE TABLE learning_schedules (
                    session_id TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL DEFAULT 0,
                    interval_hours INTEGER NOT NULL DEFAULT 24,
                    last_attempt_at DATETIME,
                    last_success_at DATETIME,
                    last_error TEXT NOT NULL DEFAULT '',
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def test_first_startup_enables_bounded_default_schedule(self):
        with patch.object(autonomy, "AUTONOMY_ENABLED", True), patch.object(
            autonomy, "AUTONOMY_INTERVAL_HOURS", 24
        ):
            autonomy.init_autonomous_evolution()
        with self.connect() as db:
            row = db.execute(
                "SELECT enabled, interval_hours FROM learning_schedules WHERE session_id = 'default'"
            ).fetchone()
        self.assertEqual(tuple(row), (1, 24))

    def test_startup_preserves_explicit_pause_and_custom_interval(self):
        with self.connect() as db:
            db.execute(
                "INSERT INTO learning_schedules(session_id, enabled, interval_hours) "
                "VALUES ('default', 0, 72)"
            )
        with patch.object(autonomy, "AUTONOMY_ENABLED", True), patch.object(
            autonomy, "AUTONOMY_INTERVAL_HOURS", 24
        ):
            autonomy.init_autonomous_evolution()
        with self.connect() as db:
            row = db.execute(
                "SELECT enabled, interval_hours FROM learning_schedules WHERE session_id = 'default'"
            ).fetchone()
        self.assertEqual(tuple(row), (0, 72))

    def test_environment_can_disable_automatic_schedule_creation(self):
        with patch.object(autonomy, "AUTONOMY_ENABLED", False):
            autonomy.init_autonomous_evolution()
        with self.connect() as db:
            row = db.execute(
                "SELECT session_id FROM learning_schedules WHERE session_id = 'default'"
            ).fetchone()
        self.assertIsNone(row)

    def test_cycle_ledger_and_status_are_persistent_and_auditable(self):
        with patch.object(autonomy, "AUTONOMY_ENABLED", True):
            autonomy.init_autonomous_evolution()
        autonomy.record_autonomous_cycle("default", "success", proposals_created=2)
        autonomy.record_autonomous_cycle("default", "error", error_code="http_502")
        status = autonomy.autonomous_evolution_status("default")
        self.assertTrue(status["enabled"])
        self.assertEqual(status["cycles"]["total"], 2)
        self.assertEqual(status["cycles"]["successful"], 1)
        self.assertEqual(status["cycles"]["failed"], 1)
        self.assertEqual(status["cycles"]["proposals_created"], 2)
        self.assertTrue(status["autonomy"]["scheduled_reflection"])
        self.assertTrue(status["autonomy"]["instruction_promotion_requires_human_approval"])


if __name__ == "__main__":
    unittest.main()
