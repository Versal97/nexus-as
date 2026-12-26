import os
import sqlite3
import tempfile
import unittest
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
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

    @staticmethod
    def request_from(ip="192.0.2.10"):
        client = type("Client", (), {"host": ip})()
        return type("RequestStub", (), {"client": client})()

    def test_password_hash_is_salted_and_verified(self):
        first = security._hash_password("correct horse battery staple")
        second = security._hash_password("correct horse battery staple")
        self.assertNotEqual(first, second)
        self.assertTrue(security._verify_password("correct horse battery staple", first))
        self.assertFalse(security._verify_password("wrong password", first))

    def test_password_verification_rejects_unbounded_or_invalid_hash_parameters(self):
        salt = "00" * 16
        digest = "00" * 32
        invalid_hashes = (
            f"pbkdf2_sha256$999999999999999999999999${salt}${digest}",
            f"pbkdf2_sha256$1${salt}${digest}",
            f"pbkdf2_sha256$310000$not-hex${digest}",
            f"pbkdf2_sha256$310000${salt}$not-hex",
        )
        for encoded in invalid_hashes:
            with self.subTest(encoded=encoded):
                self.assertFalse(security._verify_password("password", encoded))

    def test_password_verification_rejects_work_factor_above_bound_without_pbkdf2(self):
        encoded = "pbkdf2_sha256$2000001$" + ("00" * 16) + "$" + ("00" * 32)
        with patch.object(
            security.hashlib, "pbkdf2_hmac",
            side_effect=AssertionError("PBKDF2 must not run"),
        ):
            self.assertFalse(security._verify_password("password", encoded))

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
            created = security.register_account(body, self.request_from())
        self.assertEqual(created["user"]["email"], "user@example.com")
        user_id = security._decode_access_token(created["access_token"])
        self.assertEqual(user_id, created["user"]["id"])

        logged_in = security.login_account(
            security.AccountCredentials(
                email="user@example.com",
                password="a-very-long-password",
            ),
            self.request_from(),
        )
        self.assertEqual(
            security._decode_access_token(logged_in["access_token"]), user_id
        )
        with self.assertRaises(Exception):
            security.login_account(
                security.AccountCredentials(
                    email="user@example.com",
                    password="incorrect-password",
                ),
                self.request_from(),
            )


    def test_login_rate_limit_blocks_repeated_failures_without_storing_raw_identifiers(self):
        body = security.AccountCredentials(email="target@example.com", password="wrong-password")
        request = self.request_from("203.0.113.77")
        for _ in range(security.LOGIN_FAILURE_LIMIT):
            with self.assertRaises(Exception) as raised:
                security.login_account(body, request)
            self.assertEqual(getattr(raised.exception, "status_code", None), 401)

        with self.assertRaises(Exception) as raised:
            security.login_account(body, request)
        self.assertEqual(getattr(raised.exception, "status_code", None), 429)
        self.assertGreater(int(raised.exception.headers["Retry-After"]), 0)

        with self.connect() as db:
            rows = db.execute(
                "SELECT attempt_key, failures, blocked_until FROM versal_login_attempts"
            ).fetchall()
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(len(row["attempt_key"]) == 64 for row in rows))
        self.assertTrue(all(row["failures"] == security.LOGIN_FAILURE_LIMIT for row in rows if row["blocked_until"]))
        self.assertNotIn("target@example.com", " ".join(row["attempt_key"] for row in rows))
        self.assertNotIn("203.0.113.77", " ".join(row["attempt_key"] for row in rows))

    def test_concurrent_login_attempts_are_reserved_before_password_hashing(self):
        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("concurrent-user", "concurrent@example.com", "test-hash"),
            )
        body = security.AccountCredentials(
            email="concurrent@example.com", password="wrong-password"
        )
        request = self.request_from("203.0.113.211")
        calls = []
        calls_lock = Lock()

        def verify_slowly(*_args):
            with calls_lock:
                calls.append(True)
            time.sleep(0.02)
            return False

        def attempt(_):
            try:
                security.login_account(body, request)
                return 200
            except Exception as exc:
                return getattr(exc, "status_code", 500)

        with patch.object(security, "_verify_password", side_effect=verify_slowly):
            with ThreadPoolExecutor(max_workers=20) as executor:
                statuses = list(executor.map(attempt, range(20)))

        self.assertEqual(statuses.count(401), security.LOGIN_FAILURE_LIMIT)
        self.assertEqual(statuses.count(429), 20 - security.LOGIN_FAILURE_LIMIT)
        self.assertEqual(len(calls), security.LOGIN_FAILURE_LIMIT)

    def test_successful_login_clears_account_and_ip_failure_buckets(self):
        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-a", "a@example.com", "test-hash"),
            )
        body = security.AccountCredentials(email="a@example.com", password="correct-password")
        request = self.request_from("198.51.100.22")
        with patch.object(security, "_verify_password", return_value=False):
            for _ in range(3):
                with self.assertRaises(Exception):
                    security.login_account(body, request)
        with patch.object(security, "_verify_password", return_value=True):
            result = security.login_account(body, request)
        self.assertEqual(security._decode_access_token(result["access_token"]), "user-a")
        with self.connect() as db:
            count = db.execute("SELECT COUNT(*) FROM versal_login_attempts").fetchone()[0]
        self.assertEqual(count, 0)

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
                ),
                self.request_from(),
            )

    def test_registration_rate_limit_bounds_distinct_account_creation_per_ip(self):
        request = self.request_from("203.0.113.201")
        with patch.object(security, "_hash_password", return_value="test-hash"):
            for index in range(security.REGISTRATION_IP_LIMIT):
                result = security.register_account(
                    security.AccountCredentials(
                        email=f"new-{index}@example.com",
                        password="long-enough-password",
                    ),
                    request,
                )
                self.assertTrue(result["access_token"])
            with self.assertRaises(Exception) as raised:
                security.register_account(
                    security.AccountCredentials(
                        email="one-more@example.com",
                        password="long-enough-password",
                    ),
                    request,
                )
            self.assertEqual(getattr(raised.exception, "status_code", None), 429)
            self.assertGreater(int(raised.exception.headers["Retry-After"]), 0)

        with self.connect() as db:
            rows = db.execute(
                "SELECT attempt_key, failures, blocked_until FROM versal_login_attempts"
            ).fetchall()
            user_count = db.execute("SELECT COUNT(*) FROM versal_users").fetchone()[0]
        self.assertEqual(user_count, security.REGISTRATION_IP_LIMIT)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["failures"], security.REGISTRATION_IP_LIMIT)
        self.assertGreater(rows[0]["blocked_until"], 0)
        self.assertEqual(len(rows[0]["attempt_key"]), 64)
        self.assertNotIn("203.0.113.201", rows[0]["attempt_key"])

    def test_registration_rate_limit_is_scoped_per_ip(self):
        with patch.object(security, "_hash_password", return_value="test-hash"):
            for index in range(security.REGISTRATION_IP_LIMIT):
                security.register_account(
                    security.AccountCredentials(
                        email=f"ip-a-{index}@example.com",
                        password="long-enough-password",
                    ),
                    self.request_from("198.51.100.10"),
                )
            result = security.register_account(
                security.AccountCredentials(
                    email="ip-b@example.com",
                    password="long-enough-password",
                ),
                self.request_from("198.51.100.11"),
            )
        self.assertTrue(result["access_token"])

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

        def make_request(session_id, query_session_id=None):
            async def receive():
                return {
                    "type": "http.request",
                    "body": json.dumps({"session_id": session_id}).encode(),
                    "more_body": False,
                }
            query = (
                ("session_id=" + query_session_id).encode()
                if query_session_id is not None else b""
            )
            scope = {
                "type": "http",
                "method": "POST",
                "path": "/v1/private",
                "query_string": query,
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

    def test_account_token_requires_each_declared_session_source(self):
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
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=security._issue_access_token("user-a")
        )
        session_a = security.create_signed_session_id("user-a")
        session_b = security.create_signed_session_id("user-b")

        class ProtectedBody:
            model_fields = {"session_id": object()}

        query_parameter = type("Parameter", (), {"name": "session_id"})()
        body_parameter = type("Parameter", (), {"type_": ProtectedBody})()
        dependant = type("Dependant", (), {
            "query_params": [query_parameter],
            "path_params": [],
            "body_params": [body_parameter],
        })()
        route = type("Route", (), {
            "endpoint": staticmethod(lambda body: None),
            "dependant": dependant,
        })()

        def make_request(body_session_id=None, query_session_id=None):
            payload = {} if body_session_id is None else {"session_id": body_session_id}
            async def receive():
                return {
                    "type": "http.request",
                    "body": json.dumps(payload).encode(),
                    "more_body": False,
                }
            query = (
                ("session_id=" + query_session_id).encode()
                if query_session_id is not None else b""
            )
            return Request({
                "type": "http", "method": "POST", "path": "/v1/private",
                "query_string": query,
                "headers": [(b"content-type", b"application/json")],
                "route": route,
            }, receive)

        accepted = asyncio.run(security.auth(make_request(session_a, session_a), credentials))
        self.assertEqual(accepted["user_id"], "user-a")
        for request in (
            make_request(session_b, session_a),
            make_request(session_a, session_b),
            make_request(session_a, session_a + "&session_id=" + session_b),
            make_request(session_a, session_a + "&session_id="),
            make_request(session_a, None),
            make_request(None, session_a),
        ):
            with self.assertRaises(Exception) as raised:
                asyncio.run(security.auth(request, credentials))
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


    def test_ip_limit_applies_across_distinct_account_names(self):
        request = self.request_from("192.0.2.240")
        for index in range(security.LOGIN_IP_FAILURE_LIMIT):
            body = security.AccountCredentials(
                email=f"unknown-{index}@example.com",
                password="wrong-password",
            )
            with self.assertRaises(Exception) as raised:
                security.login_account(body, request)
            self.assertEqual(getattr(raised.exception, "status_code", None), 401)

        next_body = security.AccountCredentials(
            email="another-account@example.com",
            password="wrong-password",
        )
        with self.assertRaises(Exception) as raised:
            security.login_account(next_body, request)
        self.assertEqual(getattr(raised.exception, "status_code", None), 429)

    def test_login_lockout_duration_starts_at_last_allowed_attempt(self):
        keys = security._login_rate_keys("late-window@example.com", "192.0.2.245")
        start = 1_800_100_000
        for _ in range(security.LOGIN_FAILURE_LIMIT - 1):
            self.assertEqual(security._reserve_login_attempts(keys, start), 0)
        final_attempt = start + security.LOGIN_FAILURE_WINDOW_SECONDS - 60
        self.assertEqual(security._reserve_login_attempts(keys, final_attempt), 0)
        still_blocked_at_window_end = start + security.LOGIN_FAILURE_WINDOW_SECONDS + 1
        blocked_until = security._reserve_login_attempts(keys, still_blocked_at_window_end)
        self.assertEqual(
            blocked_until,
            final_attempt + security.LOGIN_BLOCK_SECONDS,
        )

    def test_account_lockout_expires_and_failure_window_restarts(self):
        body = security.AccountCredentials(
            email="window@example.com",
            password="wrong-password",
        )
        request = self.request_from("198.51.100.240")
        start = 1_800_000_000
        with patch.object(security.time, "time", return_value=start):
            for _ in range(security.LOGIN_FAILURE_LIMIT):
                with self.assertRaises(Exception) as raised:
                    security.login_account(body, request)
                self.assertEqual(getattr(raised.exception, "status_code", None), 401)
            with self.assertRaises(Exception) as raised:
                security.login_account(body, request)
            self.assertEqual(getattr(raised.exception, "status_code", None), 429)

        with patch.object(
            security.time,
            "time",
            return_value=start + security.LOGIN_BLOCK_SECONDS + 1,
        ):
            with self.assertRaises(Exception) as raised:
                security.login_account(body, request)
            self.assertEqual(getattr(raised.exception, "status_code", None), 401)

        account_key, _ = security._login_rate_keys(body.email, "198.51.100.240")[0]
        with self.connect() as db:
            row = db.execute(
                "SELECT failures, blocked_until FROM versal_login_attempts WHERE attempt_key = ?",
                (account_key,),
            ).fetchone()
        self.assertEqual(row["failures"], 1)
        self.assertEqual(row["blocked_until"], 0)


if __name__ == "__main__":
    unittest.main()
