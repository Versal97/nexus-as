import pathlib
import unittest

from backend.app.meta_observer import (
    audit_chat_answer,
    build_chat_quality_review,
    meta_observer_chat_note,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]


class MetaObserverChatIntegrationTests(unittest.TestCase):
    def test_normal_chat_audit_is_deterministic_and_reports_limited_scope(self):
        report = audit_chat_answer("Объясни задачу", "Короткий ответ без источников.", "normal")
        self.assertEqual(report["observer"], "VERSAL META-OBSERVER")
        self.assertEqual(report["mode"], "deterministic_heuristics")
        self.assertTrue(report["chat_integration"])
        self.assertEqual(report["review_priority"], "medium")
        self.assertEqual(meta_observer_chat_note(report), "")

    def test_high_and_critical_risk_require_human_review(self):
        answer = " ".join(["Проверяемый ответ"] * 30)
        high = audit_chat_answer("Юридический вопрос", answer, "high")
        critical = audit_chat_answer("Экстренная ситуация", answer, "critical")
        self.assertEqual(high["review_priority"], "high")
        self.assertEqual(critical["review_priority"], "critical")
        self.assertIn("проверка человеком", meta_observer_chat_note(high))
        self.assertIn("проверка человеком", meta_observer_chat_note(critical))
        self.assertIn("фактическая точность", meta_observer_chat_note(critical))


    def test_chat_meta_observer_flags_incorrect_arithmetic_without_provider_calls(self):
        report = audit_chat_answer("Вычисли", "2 + 2 = 5", "normal")
        self.assertEqual(report["math_audit"]["status"], "issues_detected")
        self.assertEqual(report["math_audit"]["provider_requests"], 0)
        note = meta_observer_chat_note(report)
        self.assertIn("2 + 2 = 5", note)
        self.assertIn("не проверялись", note)

    def test_chat_meta_observer_accepts_correct_arithmetic(self):
        report = audit_chat_answer("Вычисли", "2 + 2 = 4", "normal")
        self.assertEqual(report["math_audit"]["status"], "clear")
        self.assertEqual(meta_observer_chat_note(report), "")

    def test_normal_chat_quality_review_keeps_weak_signals_informational(self):
        report = audit_chat_answer(
            "Объясни задачу",
            "Короткий ответ без источников.",
            "normal",
        )
        quality = build_chat_quality_review(report)
        self.assertEqual(quality["mode"], "post_generation_chat_review")
        self.assertEqual(quality["quality_status"], "limited")
        self.assertFalse(quality["human_review_required"])
        self.assertTrue(quality["informational_signals"])
        self.assertEqual(quality["confidence"]["status"], "not_computed")
        self.assertFalse(quality["factual_verification"]["claims_independently_verified"])
        self.assertEqual(quality["execution"]["provider_calls"], 0)

    def test_high_stakes_chat_quality_review_requires_human_review(self):
        answer = " ".join(["Проверяемый ответ"] * 30)
        report = audit_chat_answer("Важное решение", answer, "high")
        quality = build_chat_quality_review(report)
        self.assertEqual(quality["quality_status"], "review_required")
        self.assertTrue(quality["human_review_required"])
        self.assertIn("meta_observer_high_priority", quality["warning_codes"])
        self.assertIn("meta_observer:human_review_required_by_risk_level", quality["warning_codes"])
        self.assertEqual(quality["execution"]["provider_calls"], 0)

    def test_chat_audit_bounds_input_without_retaining_a_copy(self):
        report = audit_chat_answer("Проверь", "x" * 12001, "normal")
        self.assertTrue(report["input_truncated"])
        self.assertTrue(report["math_audit"]["input_truncated"])
        self.assertEqual(report["math_audit"]["characters_considered"], 12000)
        self.assertEqual(report["signals"][0]["word_count"], 1)

    def test_observer_audits_answer_after_optional_second_pass(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        verify_pos = main.index("            if body.verify_answer:")
        audit_pos = main.index("observer_report = audit_chat_answer(body.message, answer, body.stakes)")
        self.assertLess(verify_pos, audit_pos)
        self.assertIn('answer += "\\n\\n" + note', main[verify_pos:audit_pos])

    def test_main_chat_and_iphone_ui_are_wired_to_observer(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('stakes: Literal["low", "normal", "high", "critical"]', main)
        self.assertIn("audit_chat_answer(body.message, answer, body.stakes)", main)
        self.assertIn('"meta_observer_note": observer_note', main)
        observer = (ROOT / "backend" / "app" / "meta_observer.py").read_text(encoding="utf-8")
        self.assertIn("quality_review = build_chat_quality_review(quality_report)", observer)
        self.assertIn('id="chatStakesSelect"', html)
        self.assertIn('stakes:chatStakesSelect?.value||"normal"', app)
        self.assertIn("data.meta_observer_note", app)
        self.assertIn("async function runChatQualityReview", app)
        self.assertIn("/v1/meta-observer/audit", app)
        self.assertIn("await runChatQualityReview", app)
        self.assertLess(
            app.index("await runAutomaticIntelligence("),
            app.index("await runChatQualityReview("),
        )


if __name__ == "__main__":
    unittest.main()
