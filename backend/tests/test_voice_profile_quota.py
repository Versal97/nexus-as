import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import voice_profile_quota as quota


class VoiceProfileQuotaTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "voices.sqlite3")

        def connect_test():
            db = sqlite3.connect(self.database_path, timeout=10)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout = 10000")
            return db

        self.connect_patch = patch.object(quota, "connect", side_effect=connect_test)
        self.connect_patch.start()
        with connect_test() as db:
            db.execute(
                "CREATE TABLE versal_voice_profiles "
                "(id TEXT PRIMARY KEY, user_id TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE versal_voice_profile_reservations ("
                "id TEXT PRIMARY KEY, user_id TEXT NOT NULL, "
                "created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL)"
            )

    def tearDown(self):
        self.connect_patch.stop()
        self.temp_dir.cleanup()

    def test_concurrent_reservations_cannot_exceed_owner_cap(self):
        barrier = Barrier(2)

        def reserve(reservation_id):
            barrier.wait()
            try:
                quota.reserve_voice_profile_slot("owner-1", reservation_id, now=100)
                return "reserved"
            except HTTPException as exc:
                return exc.status_code

        with patch.object(quota, "MAX_VOICE_PROFILES", 1):
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(reserve, ["reservation-a", "reservation-b"]))

        self.assertEqual(results.count("reserved"), 1)
        self.assertEqual(results.count(429), 1)
        with quota.connect() as db:
            count = db.execute(
                "SELECT COUNT(*) FROM versal_voice_profile_reservations WHERE user_id = ?",
                ("owner-1",),
            ).fetchone()[0]
        self.assertEqual(count, 1)

    def test_existing_profiles_and_active_reservations_share_one_cap(self):
        with quota.connect() as db:
            db.execute(
                "INSERT INTO versal_voice_profiles (id, user_id) VALUES (?, ?)",
                ("profile-1", "owner-1"),
            )
        with patch.object(quota, "MAX_VOICE_PROFILES", 2):
            quota.reserve_voice_profile_slot("owner-1", "reservation-a", now=100)
            with self.assertRaises(HTTPException) as raised:
                quota.reserve_voice_profile_slot("owner-1", "reservation-b", now=100)
        self.assertEqual(raised.exception.status_code, 429)

    def test_expired_reservations_are_reclaimed_and_failed_reservation_can_be_released(self):
        with quota.connect() as db:
            db.execute(
                "INSERT INTO versal_voice_profile_reservations "
                "(id, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                ("expired", "owner-1", 1, 99),
            )
        quota.reserve_voice_profile_slot("owner-1", "fresh", now=100)
        quota.release_voice_profile_slot("fresh", "owner-1")
        with quota.connect() as db:
            rows = db.execute(
                "SELECT id FROM versal_voice_profile_reservations WHERE user_id = ?",
                ("owner-1",),
            ).fetchall()
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
