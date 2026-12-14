import unittest

from backend.app.meta_intelligence import ReviewIn, classify_task, review_answer


class MetaIntelligenceTests(unittest.TestCase):
    def test_classifies_task_and_selects_strategy(self):
        self.assertEqual(classify_task("Проверь Python код"), "coding")
        result = review_answer(ReviewIn(task="Проверь Python код", answer="Нужно проверить тесты."))
        self.assertEqual(result["task_type"], "coding")
        self.assertIn("запустить тесты в изоляции", result["strategy"])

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

    def test_review_never_executes_or_changes_production(self):
        result = review_answer(ReviewIn(task="План работы", answer="Сначала проверить."))
        self.assertFalse(result["autonomy"]["code_executed"])
        self.assertFalse(result["autonomy"]["production_changed"])


if __name__ == "__main__":
    unittest.main()
