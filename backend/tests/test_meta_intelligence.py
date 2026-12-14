import unittest

from backend.app.meta_intelligence import (
    DeliberateIn, ReviewIn, classify_task, classify_task_details, deliberate, review_answer,
)


class MetaIntelligenceTests(unittest.TestCase):
    def test_classifies_task_and_selects_strategy(self):
        self.assertEqual(classify_task("Проверь Python код"), "coding")
        result = review_answer(ReviewIn(task="Проверь Python код", answer="Нужно проверить тесты."))
        self.assertEqual(result["task_type"], "coding")
        self.assertIn("запустить тесты в изоляции", result["strategy"])

    def test_mixed_task_classification_reports_secondary_route_and_confidence(self):
        details = classify_task_details("Исследуй API, проверь Python код и составь план")
        self.assertEqual(details["primary"], "coding")
        self.assertIn("research", details["secondary"])
        self.assertIn("planning", details["secondary"])
        self.assertGreater(details["confidence"], 0)
        self.assertLessEqual(details["confidence"], 1)

    def test_unclassified_task_has_zero_classification_confidence(self):
        details = classify_task_details("Расскажи интересную историю")
        self.assertEqual(details["primary"], "reasoning")
        self.assertEqual(details["confidence"], 0.0)
        self.assertEqual(details["secondary"], [])

    def test_review_exposes_classification_details(self):
        result = review_answer(ReviewIn(
            task="Исследуй API и составь план",
            answer="Нужно проверить источники.",
        ))
        self.assertEqual(result["task_type"], result["task_classification"]["primary"])
        self.assertIn("confidence", result["task_classification"])

    def test_no_evidence_never_claims_fact_check(self):
        result = review_answer(ReviewIn(task="Объясни результат", answer="Результат полностью верен."))
        check = result["verification"]
        self.assertEqual(check["evidence_state"], "not_provided")
        self.assertEqual(check["decision"], "needs_evidence")
        self.assertEqual(check["uncertainty"], "high")
        self.assertIsNone(check["evidence_overlap_rate"])

    def test_evidence_overlap_is_only_a_signal(self):
        result = review_answer(ReviewIn(
            task="Исследуй данные",
            answer="Python проверяет данные и запускает тесты.",
            evidence=["Python проверяет данные и запускает тесты автоматически."],
        ))
        check = result["verification"]
        self.assertEqual(check["evidence_state"], "provided")
        self.assertEqual(check["decision"], "ready_with_caveats")
        self.assertTrue(any("не доказывает истинность" in x for x in check["limitations"]))

    def test_known_conflict_blocks_ready_decision(self):
        result = review_answer(ReviewIn(
            task="Выбери вариант", answer="Вариант А лучше.",
            evidence=["Вариант А дешевле."],
            known_conflicts=["Другой источник указывает обратное."],
        ))
        self.assertEqual(result["verification"]["decision"], "revise")
        self.assertEqual(len(result["verification"]["known_conflicts"]), 1)

    def test_high_stakes_requires_human_review(self):
        result = review_answer(ReviewIn(
            task="Оцени решение", answer="Проверено по предоставленным данным.",
            evidence=["Проверено по предоставленным данным."],
            stakes="high",
        ))
        self.assertEqual(result["verification"]["decision"], "human_review")

    def test_recursive_deliberation_runs_five_distinct_roles_without_provider_calls(self):
        result = deliberate(DeliberateIn(
            task="Проведи исследование и оцени вывод",
            candidate_answer="Этот вывод гарантированно верен.",
            evidence=["В отчёте описан предварительный результат."],
        ))
        self.assertEqual(result["provider_requests"], 0)
        self.assertEqual(result["audit"]["role_count"], 5)
        self.assertEqual(
            [role["role"] for role in result["roles_executed"]],
            ["strategist", "researcher", "skeptic", "verifier", "governor"],
        )
        self.assertEqual(result["synthesis"]["decision"], "needs_review")
        self.assertEqual(result["audit"]["absolute_claim_count"], 1)

    def test_recursive_deliberation_escalates_conflicts_and_high_stakes(self):
        result = deliberate(DeliberateIn(
            task="Оцени стратегическое решение",
            candidate_answer="Вариант А лучше.",
            evidence=["Вариант А быстрее."],
            known_conflicts=["Второй источник противоречит первому."],
            stakes="high",
        ))
        self.assertEqual(result["synthesis"]["decision"], "revise")
        self.assertTrue(result["roles_executed"][-1]["human_review_required"])

    def test_recursive_deliberation_never_executes_or_changes_production(self):
        result = deliberate(DeliberateIn(
            task="Составь план",
            candidate_answer="Сначала определить цель.",
        ))
        self.assertFalse(result["audit"]["code_executed"])
        self.assertFalse(result["audit"]["production_changed"])
        self.assertTrue(result["audit"]["human_approval_required_for_changes"])

    def test_review_never_executes_or_changes_production(self):
        result = review_answer(ReviewIn(task="План работы", answer="Сначала проверить."))
        self.assertFalse(result["autonomy"]["code_executed"])
        self.assertFalse(result["autonomy"]["production_changed"])


if __name__ == "__main__":
    unittest.main()
