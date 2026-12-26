import unittest
from unittest.mock import patch

from backend.app.meta_observer import MetaObserverAuditIn, audit_answers, meta_observer_status


class MetaObserverServiceTests(unittest.TestCase):
    def test_status_is_explicit_about_limits_and_side_effects(self):
        status = meta_observer_status()
        self.assertEqual(status["version"], "1.3.0")
        self.assertTrue(status["chat_integration"])
        self.assertEqual(status["integration_scope"], "main_chat_and_standalone_audit")
        self.assertTrue(status["available"])
        self.assertFalse(status["fact_checking"])
        self.assertFalse(status["source_verification"])
        self.assertFalse(status["answer_retention"])
        self.assertFalse(status["production_changes"])

    def test_audit_uses_existing_observer_and_escalates_critical_risk(self):
        body = MetaObserverAuditIn(
            task="Проверь этот ответ",
            answers=[{"provider": "test-model", "answer": "Краткий ответ без источников."}],
            stakes="critical",
        )
        result = audit_answers(body)
        self.assertEqual(result["audit"]["observer"], "VERSAL META-OBSERVER")
        self.assertEqual(result["audit"]["review_priority"], "critical")
        self.assertIn("human_review_required_by_risk_level", result["audit"]["flags"])
        self.assertEqual(result["quality_review"]["quality_status"], "review_required")
        self.assertTrue(result["quality_review"]["human_review_required"])
        self.assertFalse(result["quality_review"]["factual_verification"]["claims_independently_verified"])
        self.assertEqual(result["quality_review"]["execution"]["provider_calls"], 0)
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["answer_retention"])
        self.assertFalse(result["execution"]["memory_write"])

    @patch("backend.app.meta_observer.observe_outputs")
    def test_audit_passes_only_supplied_answers_and_stakes(self, observer):
        observer.return_value = {"observer": "VERSAL META-OBSERVER", "review_priority": "high"}
        body = MetaObserverAuditIn(
            task="Оцени ответ",
            answers=[{"provider": "local", "answer": "Текст ответа."}],
            stakes="high",
        )
        audit_answers(body)
        observer.assert_called_once_with(
            [{"provider": "local", "status": "completed", "answer": "Текст ответа."}],
            "high",
        )

    def test_standalone_audit_version_matches_status_and_checks_arithmetic(self):
        body = MetaObserverAuditIn(
            task="Проверь вычисление",
            answers=[{"provider": "local", "answer": "2 + 2 = 5"}],
        )
        result = audit_answers(body)
        self.assertEqual(result["version"], meta_observer_status()["version"])
        self.assertEqual(result["audit"]["math_audit"]["status"], "issues_detected")
        self.assertEqual(result["audit"]["math_audit"]["mismatches"][0]["provider"], "local")
        self.assertEqual(result["math_audits"][0]["audit"]["mismatches"][0]["equation"], "2 + 2 = 5")
        self.assertEqual(result["quality_review"]["quality_status"], "review_required")
        self.assertTrue(result["quality_review"]["human_review_required"])
        self.assertIn("local_arithmetic_mismatch", result["quality_review"]["warning_codes"])
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["memory_write"])
        self.assertFalse(result["execution"]["answer_retention"])

    def test_standalone_correct_arithmetic_does_not_escalate_by_itself(self):
        body = MetaObserverAuditIn(
            task="Проверь вычисление",
            answers=[{"provider": "local", "answer": "2 + 2 = 4"}],
        )
        result = audit_answers(body)
        self.assertEqual(result["audit"]["math_audit"]["status"], "clear")
        self.assertFalse(result["quality_review"]["human_review_required"])
        self.assertNotIn("local_arithmetic_mismatch", result["quality_review"]["warning_codes"])


if __name__ == "__main__":
    unittest.main()
