import unittest

from backend.app.versal_ai6 import FACULTIES, ai6_status, build_ai6_plan
from backend.app.cognitive_core import router


class VersalAI6CoordinatorTests(unittest.TestCase):
    def test_all_ten_faculties_are_registered_once(self):
        result = ai6_status()
        self.assertEqual(result["faculty_count"], 10)
        self.assertEqual(len({item["id"] for item in FACULTIES}), 10)
        self.assertEqual(result["rollout"], "staged")
        self.assertEqual(result["existing_domain_count"], 25)
        self.assertEqual([gate["stage"] for gate in result["rollout_gates"]], [0, 1, 2, 3])
        self.assertEqual(result["rollout_gates"][0]["status"], "active")
        self.assertTrue(all(gate["status"] == "not_started" for gate in result["rollout_gates"][1:]))

    def test_faculties_reuse_existing_modules_without_claiming_independent_models(self):
        result = ai6_status()
        self.assertTrue(all(item["available_existing_modules"] for item in result["faculties"]))
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["automatic_self_modification"])
        collective = next(item for item in result["faculties"] if item["id"] == "collective")
        self.assertIn("не являются независимыми экспертами", collective["purpose"])
        self.assertEqual(collective["integration_gate"]["stage"], "inventory_only")
        self.assertFalse(collective["integration_gate"]["runtime_invocation_verified"])
        self.assertEqual(
            collective["integration_gate"]["promotion_requirements"],
            ["typed_adapter_contract", "isolated_contract_tests", "quality_and_safety_evaluation"],
        )

    def test_plan_routes_relevant_faculties_and_keeps_mandatory_review(self):
        result = build_ai6_plan("Исследуй память и разработай стратегию безопасного улучшения кода.")
        active_ids = {item["id"] for item in result["active_faculties"]}
        self.assertIn("memory", active_ids)
        self.assertIn("strategic", active_ids)
        self.assertIn("evolution", active_ids)
        self.assertIn("metacognition", active_ids)
        self.assertEqual([item["stage"] for item in result["pipeline"]], [1, 2, 3, 4, 5, 6])
        self.assertFalse(result["execution"]["tools_executed"])
        self.assertEqual(result["execution"]["provider_calls"], 0)

    def test_unmatched_task_still_gets_foundation_and_review_lenses(self):
        result = build_ai6_plan("qzxv blorp")
        active_ids = {item["id"] for item in result["active_faculties"]}
        self.assertIn("neural_reasoning", active_ids)
        self.assertIn("metacognition", active_ids)

    def test_plan_rejects_empty_non_string_and_oversized_tasks(self):
        from pydantic import ValidationError
        from backend.app.versal_ai6 import AI6PlanIn

        for value in ("", " ", None, 4, "x" * 8001):
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(ValidationError):
                    AI6PlanIn(task=value)

    def test_authenticated_api_routes_are_registered(self):
        paths = {route.path for route in router.routes}
        self.assertIn("/v1/cognition/ai6/status", paths)
        self.assertIn("/v1/cognition/ai6/plan", paths)


if __name__ == "__main__":
    unittest.main()
