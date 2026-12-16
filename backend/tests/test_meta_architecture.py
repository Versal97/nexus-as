import unittest

from backend.app.meta_architecture import MetaAssessmentIn, assess


class MetaArchitectureTests(unittest.TestCase):
    def test_missing_evidence_is_never_marked_verified(self):
        result = assess(MetaAssessmentIn(question="Проверь гипотезу", candidate="Это верно."))
        self.assertEqual(result["assessment"]["decision"], "needs_evidence")
        self.assertEqual(result["assessment"]["uncertainty"], "high")

    def test_evidence_overlap_is_only_a_caveated_signal(self):
        result = assess(MetaAssessmentIn(
            question="Проверь данные",
            candidate="Python проверяет данные и запускает тесты.",
            evidence=["Python проверяет данные и запускает тесты автоматически."],
        ))
        self.assertEqual(result["assessment"]["decision"], "ready_with_caveats")
        self.assertTrue(any("не является проверкой истинности" in x for x in result["assessment"]["limitations"]))

    def test_high_stakes_always_escalates_to_human(self):
        result = assess(MetaAssessmentIn(
            question="Оцени решение",
            candidate="Данные подтверждают этот вывод.",
            evidence=["Данные подтверждают этот вывод."],
            stakes="critical",
        ))
        self.assertEqual(result["assessment"]["decision"], "human_review")

    def test_absolute_claims_trigger_review(self):
        result = assess(MetaAssessmentIn(
            question="Проверь обещание",
            candidate="Это гарантированно безошибочно.",
            evidence=["Это гарантированно безошибочно."],
        ))
        self.assertEqual(result["assessment"]["decision"], "needs_review")
        self.assertTrue(result["assessment"]["absolute_claims_flagged"])

    def test_no_side_effects_and_human_approval(self):
        result = assess(MetaAssessmentIn(question="План", candidate="Сделать шаг."))
        self.assertFalse(result["governance"]["code_execution"])
        self.assertFalse(result["governance"]["production_mutation"])
        self.assertTrue(result["governance"]["human_approval_required_for_changes"])


if __name__ == "__main__":
    unittest.main()
