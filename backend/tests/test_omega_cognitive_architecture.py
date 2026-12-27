import unittest

from backend.app.omega_cognitive_architecture import (
    CognitiveArchitecturePlanIn,
    LAYERS,
    build_cognitive_architecture_plan,
    build_cognitive_architecture_status,
)
from backend.app.unified_core import router as unified_core_router
from backend.app.main import app as fastapi_app


class OmegaCognitiveArchitectureTests(unittest.TestCase):
    def test_ten_research_layers_are_explicit_and_unique(self):
        self.assertEqual(len(LAYERS), 10)
        self.assertEqual(len({item["id"] for item in LAYERS}), 10)
        self.assertTrue(all(item["routes"] and item["limitations"] for item in LAYERS))

    def test_status_is_derived_from_registered_routes_and_is_read_only(self):
        all_routes = {path for layer in LAYERS for path in layer["routes"]}
        result = build_cognitive_architecture_status(all_routes)
        self.assertEqual(result["status"], "all_routes_registered")
        self.assertEqual(result["counts"]["registered"], 10)
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["tasks_executed"])
        self.assertFalse(result["execution"]["production_changed"])
        self.assertFalse(result["governance"]["automatic_deployment"])

    def test_missing_routes_are_not_reported_as_available(self):
        result = build_cognitive_architecture_status([])
        self.assertEqual(result["status"], "registered_with_gaps")
        self.assertEqual(result["counts"]["not_registered"], 10)
        self.assertTrue(all(item["status"] == "not_registered" for item in result["layers"]))

    def test_plan_is_bounded_and_never_executes(self):
        body = CognitiveArchitecturePlanIn(
            objective="Исследовать проверяемое улучшение интеллектуальной архитектуры",
            domain="research",
            risk_level="high",
            available_inputs=["text", "files", "image"],
            max_hypotheses=2,
        )
        routes = {path for layer in LAYERS for path in layer["routes"]}
        result = build_cognitive_architecture_plan(body, routes)
        self.assertTrue(result["plan_only"])
        self.assertFalse(result["execution_started"])
        self.assertEqual(len(result["parallel_workstreams"]), 2)
        self.assertTrue(result["governance"]["high_stakes_review_required"])
        self.assertFalse(result["governance"]["tool_execution"])
        self.assertFalse(result["governance"]["model_training"])
        self.assertFalse(result["governance"]["deployment"])
        self.assertEqual(len(result["verification_gates"]), 5)

    def test_all_ten_layers_remain_in_text_only_plan_without_claiming_availability(self):
        body = CognitiveArchitecturePlanIn(
            objective="Составить план решения исследовательской задачи",
            available_inputs=["text"],
            max_hypotheses=10,
        )
        result = build_cognitive_architecture_plan(body, [])
        self.assertEqual(len(result["stages"]), 10)
        self.assertIn("multimodal_unification", [item["layer_id"] for item in result["stages"]])
        self.assertEqual(len(result["parallel_workstreams"]), 10)
        self.assertTrue(all(not item["registered_routes"] for item in result["stages"]))
        self.assertTrue(all(item["status"] == "capability_unavailable_or_unregistered" for item in result["stages"]))

    def test_authenticated_routes_are_registered(self):
        routes = {route.path: route for route in unified_core_router.routes}
        expected = {
            "/v1/unified-core/omega/cognitive-architecture/status",
            "/v1/unified-core/omega/cognitive-architecture/plan",
        }
        self.assertTrue(expected.issubset(routes))
        for path in expected:
            self.assertTrue(routes[path].dependant.dependencies)

    def test_every_layer_route_exists_in_real_application_openapi(self):
        registered = set(fastapi_app.openapi()["paths"])
        missing = {
            path
            for layer in LAYERS
            for path in layer["routes"]
            if path not in registered
        }
        self.assertEqual(missing, set())

    def test_blank_objective_is_rejected(self):
        with self.assertRaises(ValueError):
            CognitiveArchitecturePlanIn(objective="        ")


if __name__ == "__main__":
    unittest.main()
