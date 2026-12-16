import os
import sqlite3
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from starlette.requests import Request

from backend.app import security, password_recovery


class PasswordRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp.name, "recovery.sqlite3")
        self.db_patch = patch.object(security, "_db", self.connect)
        self.db_patch.start()
        self.secret_patch = patch.object(security, "VERSAL_AUTH_SECRET", "test-signing-secret-that-is-long-enough-123456")
        self.secret_patch.start()
        self.api_patch = patch.object(security, "API_TOKEN", "service-token-for-tests-that-is-long-enough")
        self.api_patch.start()
        security.init_identity_db()
        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                ("user-a", "a@example.com", security._hash_password("old-password-long-enough")),
            )

    def tearDown(self):
        self.api_patch.stop()
        self.secret_patch.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def request(self):
        return Request({
            "type": "http", "method": "POST", "path": "/v1/auth/request-password-reset",
            "query_string": b"", "headers": [],
            "client": ("203.0.113.10", 12345),
            "server": ("testserver", 443),
            "scheme": "https",
        })

    def test_reset_is_one_time_and_invalidates_previous_access_tokens(self):
        old_token = security._issue_access_token("user-a")
        raw_reset = "R" * 48
        digest = password_recovery._token_digest(raw_reset)
        with self.connect() as db:
            db.execute(
                "INSERT INTO versal_password_reset_tokens(token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (digest, "user-a", 4_000_000_000, 1),
            )
        result = password_recovery.reset_password(
            password_recovery.ResetPassword(token=raw_reset, password="new-password-at-least-12")
        )
        self.assertTrue(result["password_reset"])
        with self.connect() as db:
            row = db.execute("SELECT password_hash, token_version FROM versal_users WHERE id = 'user-a'").fetchone()
            self.assertEqual(row["token_version"], 1)
            self.assertTrue(security._verify_password("new-password-at-least-12", row["password_hash"]))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM versal_password_reset_tokens").fetchone()[0], 0)
        from fastapi.security import HTTPAuthorizationCredentials
        import asyncio
        with self.assertRaises(Exception) as raised:
            asyncio.run(security.user_auth(HTTPAuthorizationCredentials(scheme="Bearer", credentials=old_token)))
        self.assertEqual(getattr(raised.exception, "status_code", None), 401)
        with self.assertRaises(Exception):
            password_recovery.reset_password(
                password_recovery.ResetPassword(token=raw_reset, password="another-password-long")
            )

    def test_reset_request_sends_one_time_link_without_disclosing_account_existence(self):
        raw_tokens = []
        def capture(email, token):
            raw_tokens.append((email, token))
        with patch.object(password_recovery, "_mailer_ready", return_value=True), patch.object(
            password_recovery, "_send_reset_email", side_effect=capture
        ):
            response = password_recovery.request_password_reset(
                password_recovery.ResetRequest(email="A@Example.com"), self.request()
            )
        self.assertIn("письмо", response["message"])
        self.assertEqual(raw_tokens[0][0], "a@example.com")
        self.assertEqual(len(raw_tokens[0][1]), 43)

    def test_email_places_reset_secret_in_fragment_not_query(self):
        captured = []
        smtp = MagicMock()
        smtp_context = MagicMock()
        smtp_context.__enter__.return_value = smtp
        with patch.object(password_recovery, "VERSAL_PASSWORD_RESET_URL", "https://example.com/app/"), patch.object(
            password_recovery.smtplib, "SMTP", return_value=smtp_context
        ):
            smtp.send_message.side_effect = lambda message: captured.append(message)
            password_recovery._send_reset_email("a@example.com", "secret-reset-value")
        body = captured[0].get_content()
        link = next(line for line in body.splitlines() if "reset_token=" in line)
        parsed = urlsplit(link)
        self.assertEqual(parsed.query, "")
        self.assertEqual(parse_qs(parsed.fragment)["reset_token"], ["secret-reset-value"])

    def test_unknown_email_gets_same_public_response(self):
        with patch.object(password_recovery, "_mailer_ready", return_value=True):
            response = password_recovery.request_password_reset(
                password_recovery.ResetRequest(email="unknown@example.com"), self.request()
            )
        self.assertIn("письмо", response["message"])
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM versal_password_reset_tokens").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
