import unittest

from backend.app.provider_errors import provider_error_detail


class AuthenticationError(Exception):
    status_code = 401
    code = None
    type = None


class RateLimitError(Exception):
    status_code = 429
    code = "rate_limit_exceeded"
    type = None


class NotFoundError(Exception):
    status_code = 404
    code = "model_not_found"
    type = None


class ProviderErrorDiagnosticsTests(unittest.TestCase):
    def test_authentication_error_is_actionable(self):
        self.assertIn("OPENAI_API_KEY", provider_error_detail(AuthenticationError()))

    def test_rate_limit_error_is_actionable(self):
        self.assertIn("лимит", provider_error_detail(RateLimitError()).lower())

    def test_model_not_found_is_actionable(self):
        self.assertIn("NEXUS_MODEL", provider_error_detail(NotFoundError()))

    def test_secrets_are_redacted(self):
        detail = provider_error_detail(RuntimeError("request failed with sk-abcdefghijklmnopqrstuvwxyz123456"))
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz123456", detail)
        self.assertIn("[скрытый ключ]", detail)


if __name__ == "__main__":
    unittest.main()
