import json
import unittest
from unittest.mock import patch

from backend.app import model_hub


class ModelHubTests(unittest.TestCase):
    def test_default_model_ids_are_current_provider_defaults(self):
        self.assertEqual(model_hub.DEFAULT_MODELS["openai"], "gpt-6-luna")
        self.assertEqual(model_hub.DEFAULT_MODELS["claude"], "claude-sonnet-5-5")
        self.assertEqual(model_hub.DEFAULT_MODELS["gemini"], "gemini-3.8-flash")

    def test_provider_catalog_never_exposes_keys(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "secret-value"}, clear=True):
            result = model_hub.configured_providers()
        self.assertTrue(result[0]["configured"])
        self.assertFalse(result[1]["configured"])
        self.assertNotIn("secret-value", json.dumps(result))

    def test_openai_provider_returns_independent_answer(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, limit):
                return json.dumps({"choices": [{"message": {"content": "Independent answer"}}]}).encode()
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

    def test_oversized_provider_response_is_rejected(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, limit): return b"x" * (limit + 1)
        with patch.object(model_hub.urllib.request, "urlopen", return_value=FakeResponse()):
            with self.assertRaises(ValueError):
                model_hub._post_json("https://example.test", {}, {})

    def test_multi_provider_council_fans_out_to_distinct_providers(self):
        calls = []
        def fake(provider, task):
            calls.append(provider)
            return {"provider": provider, "status": "completed", "answer": provider + " answer"}
        body = model_hub.CouncilIn(task="Compare the approaches", providers=["openai", "claude", "gemini"])
        with patch.object(model_hub, "call_provider", side_effect=fake):
            result = model_hub.consult_model_council(body)
        self.assertEqual(set(calls), {"openai", "claude", "gemini"})
        self.assertEqual(set(result["comparison"]["completed"]), {"openai", "claude", "gemini"})
        self.assertEqual(result["status"], "completed")
        self.assertIn("не доказывает истинность", result["comparison"]["note"])


    def test_council_preserves_successful_peer_when_provider_raises(self):
        body = model_hub.CouncilIn(
            task="Compare two approaches", providers=["openai", "claude"]
        )

        def fake(provider, task):
            if provider == "openai":
                raise RuntimeError("private transport detail")
            return {
                "provider": provider,
                "status": "completed",
                "answer": "Independent peer answer",
            }

        with patch.object(model_hub, "call_provider", side_effect=fake):
            result = model_hub.consult_model_council(body)

        self.assertEqual(result["status"], "completed")
        self.assertEqual(
            [item["status"] for item in result["results"]],
            ["failed", "completed"],
        )
        self.assertEqual(result["results"][0]["error"], "RuntimeError")
        self.assertNotIn("private transport detail", json.dumps(result))
        self.assertEqual(result["comparison"]["completed"], ["claude"])
        self.assertEqual(
            result["comparison"]["failed_or_unconfigured"],
            [{"provider": "openai", "status": "failed"}],
        )

    def test_council_reports_partial_availability_without_fabricating_results(self):
        body = model_hub.CouncilIn(task="Compare", providers=["openai", "claude"])
        def fake(provider, task):
            if provider == "openai":
                return {"provider": provider, "status": "completed", "answer": "A"}
            return {"provider": provider, "status": "not_configured", "answer": ""}
        with patch.object(model_hub, "call_provider", side_effect=fake):
            result = model_hub.consult_model_council(body)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["comparison"]["completed"], ["openai"])
        self.assertEqual(result["comparison"]["failed_or_unconfigured"][0]["status"], "not_configured")


if __name__ == "__main__":
    unittest.main()
