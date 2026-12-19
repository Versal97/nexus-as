import pathlib
import unittest

from backend.app.meta_observer import audit_chat_answer, meta_observer_chat_note

ROOT = pathlib.Path(__file__).resolve().parents[2]


class MetaObserverChatIntegrationTests(unittest.TestCase):
    def test_normal_chat_audit_is_silent_and_deterministic(self):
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

    def test_chat_audit_bounds_input_without_retaining_a_copy(self):
        report = audit_chat_answer("Проверь", "x" * 12001, "normal")
        self.assertTrue(report["input_truncated"])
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
        self.assertIn('id="chatStakesSelect"', html)
        self.assertIn('stakes:chatStakesSelect?.value||"normal"', app)
        self.assertIn("data.meta_observer_note", app)


if __name__ == "__main__":
    unittest.main()
