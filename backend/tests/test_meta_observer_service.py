import unittest
from unittest.mock import patch

from backend.app.meta_observer import MetaObserverAuditIn, audit_answers, meta_observer_status


class MetaObserverServiceTests(unittest.TestCase):
    def test_status_is_explicit_about_limits_and_side_effects(self):
        status = meta_observer_status()
        self.assertEqual(status["version"], "1.2.0")
        self.assertTrue(status["chat_integration"])
        self.assertEqual(status["integration_scope"], "main_chat_post_generation_audit")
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


if __name__ == "__main__":
    unittest.main()
