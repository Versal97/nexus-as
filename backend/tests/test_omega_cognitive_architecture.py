import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app.omega_cognitive_architecture import (
    CognitiveArchitecturePlanIn,
    LAYERS,
    build_cognitive_architecture_plan,
    build_cognitive_architecture_status,
)
from backend.app.unified_core import router as unified_core_router
from backend.app.main import app as fastapi_app
from backend.app.versal_ai6 import (
    AI6AssessmentIn, AI6CreativityIn, AI6SessionAssessmentIn, ai6_status,
    build_ai6_session_coordinated_assessment,
)
from backend.app.session_authorization import account_session_auth
from backend.app.unified_core import omega_cognitive_architecture_assess_endpoint


class OmegaCognitiveArchitectureTests(unittest.TestCase):
    def test_ten_research_layers_are_explicit_and_unique(self):
        self.assertEqual(len(LAYERS), 10)
        self.assertEqual(len({item["id"] for item in LAYERS}), 10)
        self.assertTrue(all(item["routes"] and item["limitations"] for item in LAYERS))

    def test_status_is_derived_from_registered_routes_and_is_read_only(self):
        all_routes = {path for layer in LAYERS for path in layer["routes"]}
        all_routes.add("/v1/unified-core/omega/cognitive-architecture/assess")
        all_routes.add("/v1/unified-core/omega/cognitive-architecture/session-assess")
        all_routes.add("/v1/unified-core/omega/cognitive-architecture/session-simulate")
        result = build_cognitive_architecture_status(all_routes, ai6_registry=ai6_status())
        self.assertEqual(result["status"], "all_routes_registered")
        self.assertEqual(result["counts"]["registered"], 10)
        self.assertEqual(result["coordinator_routes"]["missing"], [])
        self.assertEqual(result["ai6_coverage"]["faculties_with_registered_adapters"], 10)
        self.assertTrue(result["ai6_coverage"]["all_faculties_covered"])
        self.assertTrue(all(item["ai6_integration"]["adapter_registered"] for item in result["layers"]))
        self.assertTrue(all(item["ai6_integration"]["implementation_available"] for item in result["layers"]))
        self.assertTrue(all(item["ai6_integration"]["contract_tests_declared"] for item in result["layers"]))
        self.assertTrue(all(not item["ai6_integration"]["runtime_invocation_verified"] for item in result["layers"]))
        self.assertTrue(all(item["ai6_integration"]["runtime_invocation_status"] == "not_observed" for item in result["layers"]))
        self.assertTrue(all(item["ai6_integration"]["adapter_ids"] for item in result["layers"]))
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["tasks_executed"])
        self.assertFalse(result["execution"]["production_changed"])
        self.assertFalse(result["governance"]["automatic_deployment"])

    def test_shared_assess_route_does_not_make_specialist_layers_look_registered(self):
        result = build_cognitive_architecture_status([
            "/v1/unified-core/omega/cognitive-architecture/assess"
        ])
        self.assertEqual(result["counts"]["registered"], 0)
        self.assertEqual(result["counts"]["partial"], 0)
        self.assertEqual(result["counts"]["not_registered"], 10)
        self.assertEqual(
            result["coordinator_routes"]["registered"],
            ["/v1/unified-core/omega/cognitive-architecture/assess"],
        )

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
        self.assertEqual(len(result["parallel_workstreams"]), 10)
        self.assertEqual(result["hypothesis_budget"], 2)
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
            "/v1/unified-core/omega/cognitive-architecture/assess",
            "/v1/unified-core/omega/cognitive-architecture/session-assess",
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

    def test_omega_assess_invokes_existing_typed_ai6_adapters_without_providers(self):
        result = omega_cognitive_architecture_assess_endpoint(
            AI6AssessmentIn(
                task="Проверь идею и разложи её на независимые перспективы",
                creativity=AI6CreativityIn(count=3, seed=17),
            )
        )
        adapter_ids = {item["adapter_id"] for item in result["checks"]}
        self.assertIn("collective_role_decomposition", adapter_ids)
        self.assertIn("creative_exploration_batch", adapter_ids)
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["external_actions"])
        self.assertFalse(result["execution"]["memory_write"])
        self.assertFalse(result["execution"]["code_execution"])
        self.assertFalse(result["execution"]["production_changes"])
        self.assertTrue(result["task_plan"]["execution"]["plan_only"])
        omega = result["omega_execution"]
        self.assertEqual(omega["stage_count"], 10)
        self.assertEqual(len(omega["stages"]), 10)
        parallel = next(item for item in omega["stages"] if item["layer_id"] == "parallel_reasoning")
        world_model = next(item for item in omega["stages"] if item["layer_id"] == "world_model")
        self.assertEqual(parallel["status"], "completed")
        self.assertEqual(parallel["invoked_adapter_count"], 1)
        self.assertEqual(world_model["status"], "not_requested_or_no_typed_adapter")
        self.assertFalse(omega["world_model_execution"])
        self.assertFalse(omega["independent_multi_agent_execution"])
        self.assertEqual(omega["provider_calls"], 0)
        self.assertFalse(omega["production_changes"])

    def test_session_assessment_reads_real_world_model_without_writes_or_cross_session_leakage(self):
        from backend.app import world_model

        body = AI6SessionAssessmentIn(
            session_id="session-a",
            assessment=AI6AssessmentIn(
                task="Сопоставить задачу с сохранёнными наблюдениями",
                creativity=AI6CreativityIn(count=2, seed=31),
            ),
            world_model_limit=25,
        )
        with tempfile.TemporaryDirectory() as directory:
            database_path = f"{directory}/world-model.sqlite3"

            def connect():
                db = sqlite3.connect(database_path)
                db.row_factory = sqlite3.Row
                return db

            with patch("backend.app.world_model.connect", side_effect=connect):
                world_model.init_world_model_db()
                with connect() as db:
                    db.execute(
                        "INSERT INTO world_entities(id, session_id, name, entity_type) VALUES (?, ?, ?, ?)",
                        ("entity-a", "session-a", "A", "test"),
                    )
                    db.execute(
                        "INSERT INTO world_entities(id, session_id, name, entity_type) VALUES (?, ?, ?, ?)",
                        ("entity-b", "session-a", "B", "test"),
                    )
                    db.execute(
                        "INSERT INTO world_observations(session_id, entity_id, content, source, evidence) VALUES (?, ?, ?, ?, ?)",
                        ("session-a", "entity-a", "Owner observation", "test", "observed"),
                    )
                    db.execute(
                        "INSERT INTO world_observations(session_id, entity_id, content, source, evidence) VALUES (?, ?, ?, ?, ?)",
                        ("session-b", "entity-b", "Foreign observation", "test", "observed"),
                    )
                    db.execute(
                        "INSERT INTO world_relations(session_id, source_id, target_id, relation_type, evidence, confidence) VALUES (?, ?, ?, ?, ?, ?)",
                        ("session-a", "entity-a", "entity-b", "causes", "hypothesis", 0.4),
                    )
                    db.execute(
                        "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, source, evidence, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        ("session-a", "service.state", "degraded", "2026-12-01T00:00:00Z", "monitor", "source_supported", "active"),
                    )
                    db.execute(
                        "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, source, evidence, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        ("session-b", "service.state", "healthy", "2026-12-01T00:00:00Z", "monitor", "observed", "active"),
                    )
                    before = {
                        table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                        for table in (
                            "world_entities",
                            "world_observations",
                            "world_relations",
                            "world_causal_evaluations",
                            "world_facts",
                            "world_fact_history",
                        )
                    }

                result = build_ai6_session_coordinated_assessment(body)

                with connect() as db:
                    after = {
                        table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                        for table in before
                    }

        self.assertEqual(before, after)
        world_stage = next(
            item for item in result["omega_execution"]["stages"]
            if item["layer_id"] == "world_model"
        )
        self.assertEqual(world_stage["status"], "completed")
        self.assertEqual(world_stage["invoked_adapter_count"], 1)
        self.assertTrue(result["omega_execution"]["world_model_execution"])
        self.assertTrue(result["omega_execution"]["world_model_read_only"])
        self.assertFalse(result["omega_execution"]["world_model_simulation"])
        self.assertTrue(result["execution"]["memory_read"])
        self.assertFalse(result["execution"]["memory_write"])
        self.assertEqual(result["execution"]["provider_calls"], 0)
        timeline = result["checks"][-1]["result"]
        self.assertEqual(timeline["session_id"], "session-a")
        self.assertEqual([item["content"] for item in timeline["events"]], ["Owner observation"])
        self.assertEqual(len(timeline["causal_hypotheses"]), 1)
        self.assertFalse(timeline["causal_hypotheses"][0]["independently_verified"])
        self.assertEqual(len(timeline["temporal_facts"]), 1)
        self.assertEqual(timeline["temporal_facts"][0]["fact_value"], "degraded")
        self.assertEqual(timeline["counts"]["temporal_facts"], 1)
        self.assertEqual(timeline["counts"]["fact_history"], 0)

    def test_session_assess_route_requires_account_session_guard(self):
        route = next(
            route for route in unified_core_router.routes
            if route.path == "/v1/unified-core/omega/cognitive-architecture/session-assess"
        )
        dependencies = {
            dependency.call for dependency in route.dependant.dependencies
        }
        self.assertIn(account_session_auth, dependencies)

    def test_omega_assessment_distinguishes_role_routing_from_quality_synthesis(self):
        result = omega_cognitive_architecture_assess_endpoint(
            AI6AssessmentIn(
                task="Проверь качество архитектурного решения",
                creativity=AI6CreativityIn(count=2, seed=23),
            )
        )
        coordination = result["coordination"]
        self.assertFalse(coordination["perspective_synthesis_performed"])
        self.assertFalse(coordination["synthesis_performed"])
        self.assertTrue(coordination["quality_synthesis_performed"])
        self.assertEqual(
            coordination["quality_synthesis_type"],
            "deterministic_structured_summary",
        )
        self.assertTrue(result["quality_review"]["synthesis"]["performed"])
        self.assertEqual(result["execution"]["provider_calls"], 0)

    def test_constraints_reject_blank_oversized_and_duplicate_items(self):
        invalid = (
            ["valid constraint", "   "],
            ["x" * 301],
            ["same", " same "],
        )
        for constraints in invalid:
            with self.subTest(constraints=constraints):
                with self.assertRaises(ValueError):
                    CognitiveArchitecturePlanIn(
                        objective="Проверить ограничение входных данных",
                        constraints=constraints,
                    )

    def test_available_inputs_reject_duplicates(self):
        with self.assertRaises(ValueError):
            CognitiveArchitecturePlanIn(
                objective="Проверить дублирование входных данных",
                available_inputs=["text", "image", "text"],
            )

    def test_constraints_are_trimmed_without_silent_truncation(self):
        body = CognitiveArchitecturePlanIn(
            objective="Проверить нормализацию ограничений",
            constraints=["  не менять production  ", "не использовать платные API"],
        )
        self.assertEqual(
            body.constraints,
            ["не менять production", "не использовать платные API"],
        )

    def test_blank_objective_is_rejected(self):
        with self.assertRaises(ValueError):
            CognitiveArchitecturePlanIn(objective="        ")


    def test_session_simulate_route_requires_account_session_guard(self):
        route = next(
            route for route in unified_core_router.routes
            if route.path == "/v1/unified-core/omega/cognitive-architecture/session-simulate"
        )
        dependencies = {dependency.call for dependency in route.dependant.dependencies}
        self.assertIn(account_session_auth, dependencies)


if __name__ == "__main__":
    unittest.main()
