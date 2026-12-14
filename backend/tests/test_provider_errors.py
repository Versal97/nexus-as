import unittest

from backend.app.provider_errors import provider_error_detail, provider_error_metadata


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


class QuotaError(Exception):
    status_code = 429
    code = None
    type = None
    body = {"error": {"code": "insufficient_quota"}}


class GenericAPIError(Exception):
    status_code = None
    code = None
    type = None
    body = {"error": {"code": "invalid_model_parameter"}}


class ProviderErrorDiagnosticsTests(unittest.TestCase):
    def test_authentication_error_is_actionable(self):
        self.assertIn("авторизацию", provider_error_detail(AuthenticationError()))

    def test_rate_limit_error_is_actionable(self):
        self.assertIn("лимит", provider_error_detail(RateLimitError()).lower())

    def test_model_not_found_is_actionable(self):
        self.assertIn("404", provider_error_detail(NotFoundError()))

    def test_insufficient_quota_is_distinguished(self):
        self.assertIn("Квота", provider_error_detail(QuotaError()))

    def test_api_error_code_is_extracted_without_exposing_raw_body(self):
        detail = provider_error_detail(GenericAPIError())
        metadata = provider_error_metadata(GenericAPIError())
        self.assertIn("invalid_model_parameter", detail)
        self.assertEqual(metadata["code"], "invalid_model_parameter")
        self.assertNotIn(str(GenericAPIError.body), detail)

    def test_secrets_are_not_exposed_in_diagnostics(self):
        class SecretError(Exception):
            status_code = None
            code = "secret-code"
            body = {"message": "sk-abcdefghijklmnopqrstuvwxyz123456"}
        detail = provider_error_detail(SecretError())
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz123456", detail)


if __name__ == "__main__":
    unittest.main()
