import unittest

from fastapi import HTTPException

from backend.app.advanced_intelligence import (
    REASONING_METHODS,
    list_intelligence_variants,
    solver_method,
)
from backend.app.agent_orchestrator import validate_plan


class IntelligenceExpansionTests(unittest.TestCase):
    def test_catalog_has_exactly_one_thousand_stable_variants(self):
        first = list_intelligence_variants(0, 100)
        last = list_intelligence_variants(900, 100)
        self.assertEqual(first["total"], 1000)
        self.assertEqual(len(first["items"]), 100)
        self.assertEqual(len(last["items"]), 100)
        self.assertEqual(len(REASONING_METHODS), 40)
        self.assertEqual(len({x["id"] for x in first["items"] + last["items"]}), 200)
        self.assertTrue(all(x["implementation_status"] == "roadmap" for x in first["items"]))

    def test_catalog_pagination_is_bounded(self):
        with self.assertRaises(HTTPException):
            list_intelligence_variants(-1, 20)
        with self.assertRaises(HTTPException):
            list_intelligence_variants(0, 101)
        with self.assertRaises(HTTPException):
            list_intelligence_variants(1000, 20)

    def test_solver_method_has_verification_and_recovery(self):
        method = solver_method()
        stage_ids = [item["id"] for item in method["stages"]]
        self.assertIn("alternatives", stage_ids)
        self.assertIn("apply", stage_ids)
        self.assertIn("verify", stage_ids)
        self.assertFalse(method["recovery"]["automatic_retries"])

    def test_plan_preserves_bounded_alternatives_and_fallback(self):
        plan = validate_plan({
            "title": "Проверка",
            "summary": "Сравнение вариантов",
            "selected_approach": "Вариант А",
            "alternatives": [
                {"name": "А", "pros": ["быстро"], "cons": ["ограничено"]},
                {"name": "Б", "pros": ["надёжно"], "cons": []},
            ],
            "fallback_plan": "Использовать вариант Б",
            "steps": [{"description": "Проверить", "capability": "conversation"}],
        })
        self.assertEqual(plan["selected_approach"], "Вариант А")
        self.assertEqual(len(plan["alternatives"]), 2)
        self.assertEqual(plan["fallback_plan"], "Использовать вариант Б")


if __name__ == "__main__":
    unittest.main()
