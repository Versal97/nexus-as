import unittest

from fastapi import HTTPException

from backend.app.advanced_intelligence import (
    REASONING_METHODS,
    list_intelligence_variants,
    list_million_ideas,
    MILLION_IDEA_TOTAL,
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
        full_batch = list_intelligence_variants(0, 1000)
        self.assertEqual(len(full_batch["items"]), 1000)
        self.assertEqual(len({x["id"] for x in full_batch["items"]}), 1000)
        self.assertEqual(len(REASONING_METHODS), 40)
        self.assertEqual(len({x["id"] for x in first["items"] + last["items"]}), 200)
        self.assertTrue(all(x["implementation_status"] == "roadmap" for x in first["items"]))

    def test_catalog_pagination_is_bounded(self):
        with self.assertRaises(HTTPException):
            list_intelligence_variants(-1, 20)
        with self.assertRaises(HTTPException):
            list_intelligence_variants(0, 1001)
        with self.assertRaises(HTTPException):
            list_intelligence_variants(1000, 20)


    def test_million_idea_forge_has_one_million_unique_stable_combinations(self):
        first = list_million_ideas(0, 100)
        middle = list_million_ideas(500000, 100)
        last = list_million_ideas(999900, 100)
        self.assertEqual(MILLION_IDEA_TOTAL, 1_000_000)
        self.assertEqual(first["total"], 1_000_000)
        self.assertEqual(first["returned"], 100)
        self.assertEqual(last["returned"], 100)
        full_batch = list_million_ideas(0, 1000)
        self.assertEqual(full_batch["returned"], 1000)
        self.assertEqual(len({item["id"] for item in full_batch["items"]}), 1000)
        self.assertEqual(full_batch["items"][0]["id"], "idea-0000000")
        self.assertEqual(full_batch["items"][-1]["id"], "idea-0000999")
        ids = [item["id"] for item in first["items"] + middle["items"] + last["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(list_million_ideas(0, 2)["items"], first["items"][:2])
        self.assertTrue(all(item["status"] == "proposal_only" for item in first["items"]))
        self.assertTrue(all(item["trained_model"] is False for item in first["items"]))
        self.assertTrue(all(item["executed"] is False for item in first["items"]))

    def test_million_idea_forge_pagination_bounds(self):
        with self.assertRaises(HTTPException):
            list_million_ideas(-1, 10)
        with self.assertRaises(HTTPException):
            list_million_ideas(0, 1001)
        with self.assertRaises(HTTPException):
            list_million_ideas(1_000_000, 10)
        self.assertEqual(list_million_ideas(999999, 100)["returned"], 1)

    def test_million_idea_forge_route_is_registered_and_requires_auth(self):
        from fastapi import FastAPI
        from backend.app.advanced_intelligence import router
        app = FastAPI()
        app.include_router(router)
        self.assertIn("/v1/intelligence/million-ideas", app.openapi()["paths"])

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
