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

    def test_password_verification_rejects_out_of_range_iterations_before_pbkdf2(self):
        salt = "00" * 16
        digest = "00" * 32
        invalid_hashes = (
            "pbkdf2_sha256$999999999999999999999999$" + salt + "$" + digest,
            "pbkdf2_sha256$99999$" + salt + "$" + digest,
            "pbkdf2_sha256$2000001$" + salt + "$" + digest,
        )
        with patch.object(
            security.hashlib, "pbkdf2_hmac",
            side_effect=AssertionError("PBKDF2 must not run for an out-of-range work factor"),
        ):
            for encoded in invalid_hashes:
                with self.subTest(encoded=encoded):
                    self.assertFalse(security._verify_password("password", encoded))

    def test_password_verification_rejects_malformed_hash_fields_before_pbkdf2(self):
        salt = "00" * 16
        digest = "00" * 32
        invalid_hashes = (
            "other_algorithm$310000$" + salt + "$" + digest,
            "pbkdf2_sha256$３１００００$" + salt + "$" + digest,
            "pbkdf2_sha256$310000$not-hex$" + digest,
            "pbkdf2_sha256$310000$" + salt + "$not-hex",
            "pbkdf2_sha256$310000$" + salt[:-2] + "$" + digest,
            "pbkdf2_sha256$310000$" + salt + "$" + digest[:-2],
        )
        with patch.object(
            security.hashlib, "pbkdf2_hmac",
            side_effect=AssertionError("PBKDF2 must not run for malformed stored hashes"),
        ):
            for encoded in invalid_hashes:
                with self.subTest(encoded=encoded):
                    self.assertFalse(security._verify_password("password", encoded))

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

        def protected_endpoint(body: ProtectedBody, session_id: str):
            return None

        def make_request(body_session_id, query_session_ids=()):
            async def receive():
                return {
                    "type": "http.request",
                    "body": json.dumps({"session_id": body_session_id}).encode(),
                    "more_body": False,
                }
            from urllib.parse import urlencode
            query = urlencode([("session_id", value) for value in query_session_ids]).encode()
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
        accepted = asyncio.run(security.auth(make_request(session_a, [session_a]), credentials))
        self.assertEqual(accepted["user_id"], "user-a")
        for body_session, query_sessions in (
            (session_b, [session_a]),
            (session_a, [session_b]),
            (session_a, [session_a, session_b]),
            (session_a, [session_a, ""]),
            (session_a, []),
        ):
            with self.subTest(body_session=body_session, query_sessions=query_sessions):
                with self.assertRaises(Exception) as raised:
                    asyncio.run(security.auth(make_request(body_session, query_sessions), credentials))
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


    def test_http_route_rejects_cross_account_body_and_query_session_mismatch(self):
        from fastapi import Body, Depends, FastAPI, Query
        from fastapi.testclient import TestClient
        from pydantic import BaseModel
        from backend.app.session_authorization import account_session_auth

        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-a", "a@example.com", security._hash_password("password-a-long-enough")),
            )
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-b", "b@example.com", security._hash_password("password-b-long-enough")),
            )

        class SessionBody(BaseModel):
            session_id: str

        app = FastAPI()

        @app.post("/v1/private")
        def private_route(
            body: SessionBody = Body(...),
            session_id: str = Query(...),
            principal: dict = Depends(account_session_auth),
        ):
            return {"user_id": principal["user_id"], "body_session": body.session_id}

        @app.get("/v1/private/session/{session_id}")
        def private_path_session(
            session_id: str,
            principal: dict = Depends(account_session_auth),
        ):
            return {"user_id": principal["user_id"], "session_id": session_id}

        client = TestClient(app)
        token_a = security._issue_access_token("user-a")
        session_a = security.create_signed_session_id("user-a")
        session_b = security.create_signed_session_id("user-b")
        headers = {"Authorization": f"Bearer {token_a}"}

        accepted = client.post(
            "/v1/private", params={"session_id": session_a},
            json={"session_id": session_a}, headers=headers,
        )
        self.assertEqual(accepted.status_code, 200, accepted.text)
        for body_session, query_session in ((session_b, session_a), (session_a, session_b)):
            response = client.post(
                "/v1/private", params={"session_id": query_session},
                json={"session_id": body_session}, headers=headers,
            )
            self.assertEqual(response.status_code, 403, response.text)
        duplicate_query = client.post(
            "/v1/private", params=[("session_id", session_a), ("session_id", session_b)],
            json={"session_id": session_a}, headers=headers,
        )
        self.assertEqual(duplicate_query.status_code, 403, duplicate_query.text)
        own_path = client.get(f"/v1/private/session/{session_a}", headers=headers)
        self.assertEqual(own_path.status_code, 200, own_path.text)
        foreign_path = client.get(f"/v1/private/session/{session_b}", headers=headers)
        self.assertEqual(foreign_path.status_code, 403, foreign_path.text)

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


    def test_account_auth_validates_multipart_session_used_by_audio_routes(self):
        from fastapi import Depends, FastAPI, File, Form, UploadFile
        from fastapi.testclient import TestClient

        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-a", "a@example.com", security._hash_password("password-a-long-enough")),
            )
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-b", "b@example.com", security._hash_password("password-b-long-enough")),
            )

        app = FastAPI()

        @app.post("/v1/audio/transcribe")
        def audio_route(
            file: UploadFile = File(...),
            session_id: str = Form(...),
            principal: dict = Depends(security.auth),
        ):
            return {"session_id": session_id, "user_id": principal["user_id"]}

        client = TestClient(app)
        headers = {"Authorization": f"Bearer {security._issue_access_token('user-a')}"}
        own = security.create_signed_session_id("user-a")
        foreign = security.create_signed_session_id("user-b")

        accepted = client.post(
            "/v1/audio/transcribe",
            data={"session_id": own},
            files={"file": ("voice.m4a", b"audio", "audio/mp4")},
            headers=headers,
        )
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertEqual(accepted.json()["session_id"], own)

        rejected = client.post(
            "/v1/audio/transcribe",
            data={"session_id": foreign},
            files={"file": ("voice.m4a", b"audio", "audio/mp4")},
            headers=headers,
        )
        self.assertEqual(rejected.status_code, 403, rejected.text)


if __name__ == "__main__":
    unittest.main()
