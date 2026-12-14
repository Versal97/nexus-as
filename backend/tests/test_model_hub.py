import json
import unittest
from unittest.mock import patch

from backend.app import model_hub


class ModelHubTests(unittest.TestCase):
    def test_provider_catalog_reports_configuration_without_exposing_keys(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "secret-value"}, clear=True):
            result = model_hub.configured_providers()
        self.assertTrue(result[0]["configured"])
        self.assertFalse(result[1]["configured"])
        self.assertNotIn("secret-value", json.dumps(result))

    def test_openai_provider_uses_configured_key_and_returns_answer(self):
        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                return json.dumps({
                    "choices": [{"message": {"content": "Independent answer"}}]
                }).encode()

        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}, clear=True):
            with patch.object(model_hub.urllib.request, "urlopen", return_value=FakeResponse()) as mocked:
                result = model_hub.call_provider("openai", "Explain the design")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["answer"], "Independent answer")
        self.assertIn("Bearer test-key", mocked.call_args.args[0].headers["Authorization"])

    def test_unconfigured_provider_is_not_called(self):
        with patch.dict("os.environ", {}, clear=True):
            result = model_hub.call_provider("claude", "Hello")
        self.assertEqual(result["status"], "not_configured")
        self.assertEqual(result["answer"], "")


if __name__ == "__main__":
    unittest.main()
