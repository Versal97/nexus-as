import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import security


class IdentitySecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp.name, "identity.sqlite3")
        self.patch_db = patch.object(security, "_db", self.connect)
        self.patch_db.start()
        self.patch_secret = patch.object(security, "VERSAL_AUTH_SECRET", "test-signing-secret-that-is-long-enough-123456")
        self.patch_secret.start()
        self.patch_api_token = patch.object(security, "API_TOKEN", "service-token-for-tests-that-is-long-enough")
        self.patch_api_token.start()
        security.init_identity_db()

    def tearDown(self):
        self.patch_api_token.stop()
        self.patch_secret.stop()
        self.patch_db.stop()
        self.temp.cleanup()

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def test_password_hash_is_salted_and_verified(self):
        first = security._hash_password("correct horse battery staple")
        second = security._hash_password("correct horse battery staple")
        self.assertNotEqual(first, second)
        self.assertTrue(security._verify_password("correct horse battery staple", first))
        self.assertFalse(security._verify_password("wrong password", first))

    def test_signed_session_is_bound_to_exact_account_and_tamper_evident(self):
        session_id = security.create_signed_session_id("user-a")
        self.assertLessEqual(len(session_id), 128)
        self.assertTrue(security.verify_signed_session_id(session_id, "user-a"))
        self.assertFalse(security.verify_signed_session_id(session_id, "user-b"))
        self.assertFalse(security.verify_signed_session_id(session_id + "x", "user-a"))

    def test_account_register_and_login_issue_account_scoped_access_token(self):
        body = security.AccountCredentials(
            email="User@Example.com",
            password="a-very-long-password",
        )
        with patch.object(security, "VERSAL_REGISTRATION_ENABLED", True):
            created = security.register_account(body)
        self.assertEqual(created["user"]["email"], "user@example.com")
        user_id = security._decode_access_token(created["access_token"])
        self.assertEqual(user_id, created["user"]["id"])

        logged_in = security.login_account(
            security.AccountCredentials(
                email="user@example.com",
                password="a-very-long-password",
            )
        )
        self.assertEqual(
            security._decode_access_token(logged_in["access_token"]), user_id
        )
        with self.assertRaises(Exception):
            security.login_account(
                security.AccountCredentials(
                    email="user@example.com",
                    password="incorrect-password",
                )
            )

    def test_registration_rejects_short_password(self):
        with self.assertRaises(Exception):
            security.register_account(
                security.AccountCredentials(
                    email="short@example.com",
                    password="short",
                )
            )


if __name__ == "__main__":
    unittest.main()
