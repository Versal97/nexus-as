import unittest
from types import SimpleNamespace

from backend.app.provider_errors import provider_error_detail


class ProviderErrorDiagnosticsTests(unittest.TestCase):
    def test_authentication_error_is_actionable(self):
        exc = SimpleNamespace(status_code=401, code=None, type=None)
        exc.__class__.__name__ = "AuthenticationError"
        self.assertIn("OPENAI_API_KEY", provider_error_detail(exc))

    def test_rate_limit_error_is_actionable(self):
        exc = SimpleNamespace(status_code=429, code="rate_limit_exceeded", type=None)
        self.assertIn("лимит", provider_error_detail(exc).lower())

    def test_model_not_found_is_actionable(self):
        exc = SimpleNamespace(status_code=404, code="model_not_found", type=None)
        self.assertIn("NEXUS_MODEL", provider_error_detail(exc))

    def test_secrets_are_redacted(self):
        exc = RuntimeError("request failed with sk-abcdefghijklmnopqrstuvwxyz123456")
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz123456", provider_error_detail(exc))
        self.assertIn("[скрытый ключ]", provider_error_detail(exc))


if __name__ == "__main__":
    unittest.main()
