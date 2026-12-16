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

    def test_logout_revokes_the_access_token_server_side(self):
        import asyncio
        from fastapi.security import HTTPAuthorizationCredentials

        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-a", "a@example.com", security._hash_password("password-a-long-enough")),
            )
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=security._issue_access_token("user-a")
        )
        principal = asyncio.run(security.user_auth(credentials))
        result = security.logout_account(principal)
        self.assertTrue(result["logged_out"])
        with self.assertRaises(Exception) as raised:
            asyncio.run(security.user_auth(credentials))
        self.assertEqual(getattr(raised.exception, "status_code", None), 401)

    def test_registration_rejects_short_password(self):
        with self.assertRaises(Exception):
            security.register_account(
                security.AccountCredentials(
                    email="short@example.com",
                    password="short",
                )
            )

    def test_profile_memory_session_is_stable_and_account_specific(self):
        profile_a = security.create_signed_session_id("user-a", "0" * 32)
        profile_a_again = security.create_signed_session_id("user-a", "0" * 32)
        profile_b = security.create_signed_session_id("user-b", "0" * 32)
        self.assertEqual(profile_a, profile_a_again)
        self.assertNotEqual(profile_a, profile_b)
        self.assertTrue(security.verify_signed_session_id(profile_a, "user-a"))
        self.assertFalse(security.verify_signed_session_id(profile_a, "user-b"))

    def test_account_token_cannot_read_another_accounts_signed_session(self):
        from fastapi import Request
        from fastapi.security import HTTPAuthorizationCredentials
        import asyncio
        import json

        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-a", "a@example.com", security._hash_password("password-a-long-enough")),
            )
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-b", "b@example.com", security._hash_password("password-b-long-enough")),
            )
        token_a = security._issue_access_token("user-a")
        session_a = security.create_signed_session_id("user-a")
        session_b = security.create_signed_session_id("user-b")

        class ProtectedBody:
            model_fields = {"session_id": object()}

        def protected_endpoint(body: ProtectedBody):
            return None

        def make_request(session_id):
            async def receive():
                return {
                    "type": "http.request",
                    "body": json.dumps({"session_id": session_id}).encode(),
                    "more_body": False,
                }
            scope = {
                "type": "http",
                "method": "POST",
                "path": "/v1/private",
                "query_string": b"",
                "headers": [(b"content-type", b"application/json")],
                "route": type("Route", (), {"endpoint": staticmethod(protected_endpoint)})(),
            }
            return Request(scope, receive)

        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=token_a
        )
        accepted = asyncio.run(security.auth(make_request(session_a), credentials))
        self.assertEqual(accepted["user_id"], "user-a")
        with self.assertRaises(Exception) as raised:
            asyncio.run(security.auth(make_request(session_b), credentials))
        self.assertEqual(getattr(raised.exception, "status_code", None), 403)

    def test_account_token_cannot_trigger_global_scheduler_or_server_admin(self):
        from fastapi import Request
        from fastapi.security import HTTPAuthorizationCredentials
        import asyncio

        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-a", "a@example.com", security._hash_password("password-a-long-enough")),
            )
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=security._issue_access_token("user-a")
        )
        for path in ("/v1/learning/run-due", "/v1/server-control/render/services"):
            request = Request({
                "type": "http",
                "method": "POST",
                "path": path,
                "query_string": b"",
                "headers": [],
                "route": type("Route", (), {"endpoint": staticmethod(lambda: None)})(),
            })
            with self.assertRaises(Exception) as raised:
                asyncio.run(security.auth(request, credentials))
            self.assertEqual(getattr(raised.exception, "status_code", None), 403)

    def test_legacy_service_credential_keeps_automation_compatibility(self):
        from fastapi import Request
        from fastapi.security import HTTPAuthorizationCredentials
        import asyncio

        def protected_endpoint(session_id: str = "default"):
            return None

        request = Request({
            "type": "http",
            "method": "GET",
            "path": "/v1/learning/overview",
            "query_string": b"",
            "headers": [],
            "route": type("Route", (), {"endpoint": staticmethod(protected_endpoint)})(),
        })
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=security.API_TOKEN
        )
        result = asyncio.run(security.auth(request, credentials))
        self.assertEqual(result["type"], "service")

    def test_account_token_requires_signed_session_for_session_scoped_routes(self):
        from fastapi import Request
        from fastapi.security import HTTPAuthorizationCredentials
        import asyncio

        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-a", "a@example.com", security._hash_password("password-a-long-enough")),
            )
        token = security._issue_access_token("user-a")

        def protected_endpoint(session_id: str = "default"):
            return None

        request = Request({
            "type": "http",
            "method": "GET",
            "path": "/v1/private",
            "query_string": b"",
            "headers": [],
            "route": type("Route", (), {"endpoint": staticmethod(protected_endpoint)})(),
        })
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        with self.assertRaises(Exception) as raised:
            asyncio.run(security.auth(request, credentials))
        self.assertEqual(getattr(raised.exception, "status_code", None), 403)


if __name__ == "__main__":
    unittest.main()
