import unittest
from unittest.mock import patch

from backend.app.omni_intelligence import OmniRunIn, compare_outputs, observe_outputs, run_omni_intelligence


class OmniIntelligenceTests(unittest.TestCase):
    def test_no_provider_results_never_claim_success(self):
        result = compare_outputs([
            {"provider": "openai", "status": "not_configured", "answer": ""}
        ], "normal")
        self.assertEqual(result["decision"], "no_provider_available")
        self.assertIsNone(result["agreement_signal"])

    def test_one_provider_is_not_misrepresented_as_council_consensus(self):
        result = compare_outputs([
            {"provider": "openai", "status": "completed", "answer": "Проверь данные по источникам."}
        ], "normal")
        self.assertEqual(result["decision"], "single_provider_only")
        self.assertEqual(result["completed_provider_count"], 1)

    def test_high_stakes_always_escalates_to_human(self):
        result = compare_outputs([
            {"provider": "openai", "status": "completed", "answer": "A"},
            {"provider": "claude", "status": "completed", "answer": "A"},
        ], "critical")
        self.assertEqual(result["decision"], "human_review")

    def test_similarity_is_labeled_as_signal_not_truth(self):
        result = compare_outputs([
            {"provider": "openai", "status": "completed", "answer": "Python проверяет данные."},
            {"provider": "gemini", "status": "completed", "answer": "Python проверяет данные."},
        ], "normal")
        self.assertEqual(result["decision"], "needs_external_verification")
        self.assertIn("не подтверждает истинность", result["reason"])


    def test_meta_observer_marks_sources_as_unverified(self):
        result = observe_outputs([
            {"provider": "openai", "status": "completed", "answer": "По данным https://example.com это подтверждено. Но проверить нужно отдельно."}
        ], "normal")
        self.assertEqual(result["observer"], "VERSAL META-OBSERVER")
        self.assertTrue(result["signals"][0]["source_language_detected"])
        self.assertEqual(result["signals"][0]["source_verification"], "not_performed")
        self.assertIn("не проверялись", result["assessment"])
        self.assertEqual(result["signals"][0]["source_verification"], "not_performed")

    def test_meta_observer_handles_empty_and_non_string_payloads(self):
        result = observe_outputs([
            {"provider": "openai", "status": "completed", "answer": None},
            {"provider": "gemini", "status": "completed", "answer": 123},
        ], "normal")
        self.assertEqual(result["signals"], [
            {"provider": "gemini", "word_count": 1, "length_signal": "very_short",
             "uncertainty_language_detected": False, "source_language_detected": False,
             "source_verification": "not_performed"}
        ])
        self.assertIn("very_short_answer:gemini", result["flags"])

    def test_meta_observer_escalates_critical_stakes(self):
        result = observe_outputs([
            {"provider": "openai", "status": "completed", "answer": "Короткий ответ."}
        ], "critical")
        self.assertEqual(result["review_priority"], "critical")
        self.assertIn("human_review_required_by_risk_level", result["flags"])

    def test_meta_observer_detects_missing_answers_and_provider_failures(self):
        result = observe_outputs([
            {"provider": "openai", "status": "failed", "answer": ""}
        ], "normal")
        self.assertEqual(result["review_priority"], "high")
        self.assertIn("no_completed_answers", result["flags"])
        self.assertIn("provider_failures", result["flags"])

    @patch("backend.app.omni_intelligence.call_provider")
    def test_provider_exception_does_not_discard_successful_peer(self, call):
        call.side_effect = [
            RuntimeError("provider transport failed"),
            {"provider": "claude", "status": "completed", "answer": "Второй ответ."},
        ]
        result = run_omni_intelligence(OmniRunIn(task="Сравни два решения", providers=["openai", "claude"]))
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["results"][0]["status"], "failed")
        self.assertEqual(result["results"][0]["error"], "RuntimeError")
        self.assertEqual(result["execution"]["completed_providers"], ["claude"])

    @patch("backend.app.omni_intelligence.call_provider")
    def test_run_omni_returns_provider_status_and_no_side_effects(self, call):
        call.side_effect = [
            {"provider": "openai", "status": "completed", "answer": "Первый ответ."},
            {"provider": "claude", "status": "not_configured", "answer": ""},
        ]
        result = run_omni_intelligence(OmniRunIn(task="Сравни два решения", providers=["openai", "claude"]))
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["execution"]["completed_providers"], ["openai"])
        self.assertFalse(result["execution"]["memory_write"])
        self.assertFalse(result["execution"]["code_execution"])
        self.assertFalse(result["execution"]["production_changes"])
        self.assertEqual(result["meta_observer"]["observer"], "VERSAL META-OBSERVER")
        self.assertEqual(result["meta_observer"]["mode"], "deterministic_heuristics")


if __name__ == "__main__":
    unittest.main()
