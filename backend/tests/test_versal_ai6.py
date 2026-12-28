import unittest
from pathlib import Path

from backend.app.versal_ai6 import (
    ADAPTER_CONTRACTS,
    implemented_adapter_ids,
    AI6AssessmentIn,
    AI6CollectiveReviewIn,
    AI6DocumentExtractIn,
    AI6AutonomyReviewIn,
    AI6AutonomyStepIn,
    AI6CreativityIn,
    AI6ContextQueryIn,
    AI6MemoryQueryIn,
    FACULTIES,
    ai6_status,
    build_ai6_assessment,
    build_ai6_coordinated_assessment,
    build_ai6_collective_review,
    build_ai6_document_extract,
    build_ai6_autonomy_review,
    build_ai6_creativity,
    build_ai6_context_retrieval,
    build_ai6_memory_retrieval,
    build_ai6_plan,
)
from backend.app.cognitive_core import router


class VersalAI6CoordinatorTests(unittest.TestCase):
    def test_single_adapter_registry_matches_models_handlers_and_named_tests(self):
        implemented = implemented_adapter_ids()
        self.assertEqual(implemented, frozenset(ADAPTER_CONTRACTS))
        test_source = Path(__file__).read_text(encoding="utf-8")
        declared_tests = {
            test_id
            for contract in ADAPTER_CONTRACTS.values()
            for test_id in contract["test_contracts"]
        }
        self.assertTrue(declared_tests)
        self.assertTrue(all(f"def {test_id}(" in test_source for test_id in declared_tests))
        faculty_adapter_ids = {
            adapter_id
            for faculty in FACULTIES
            for adapter_id in ADAPTER_CONTRACTS
            if ADAPTER_CONTRACTS[adapter_id]["faculty"] == faculty["id"]
        }
        self.assertEqual(faculty_adapter_ids, set(ADAPTER_CONTRACTS))

    def test_collective_adapter_routes_roles_without_running_agents(self):
        request = AI6CollectiveReviewIn(perspectives=["technical", "risk", "user_impact"])
        first = build_ai6_collective_review("Проверь архитектуру, безопасность и влияние на пользователя", request)
        second = build_ai6_collective_review("Проверь архитектуру, безопасность и влияние на пользователя", request)
        self.assertEqual(first["adapter_id"], "collective_role_decomposition")
        self.assertEqual(first["roles"], second["roles"])
        self.assertEqual([item["role"] for item in first["roles"]], ["technical", "risk", "user_impact"])
        self.assertFalse(first["synthesis_performed"])
        self.assertEqual(first["execution"]["provider_calls"], 0)
        self.assertEqual(first["execution"]["model_invocations"], 0)
        self.assertFalse(first["execution"]["memory_write"])
        self.assertFalse(first["execution"]["production_changes"])
        with self.assertRaises(ValueError):
            AI6CollectiveReviewIn(perspectives=["risk", "risk"])

    def test_collective_review_is_invoked_by_assessment_without_provider_calls(self):
        result = build_ai6_assessment(AI6AssessmentIn(
            task="Проведи многосторонний анализ",
            collective_review=AI6CollectiveReviewIn(perspectives=["risk"]),
        ))
        self.assertEqual(result["checks"][0]["adapter_id"], "collective_role_decomposition")
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["external_actions"])

    def test_offline_document_extraction_is_bounded_and_provider_free(self):
        request = AI6DocumentExtractIn(extension="csv", content_base64="YSxiCjEsMg==")
        result = build_ai6_document_extract(request)
        self.assertEqual(result["adapter_id"], "offline_document_text_extraction")
        self.assertIn("a | b", result["extracted_text"])
        self.assertIn("1 | 2", result["extracted_text"])
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["memory_write"])
        self.assertFalse(result["execution"]["file_persisted"])
        with self.assertRaises(ValueError):
            build_ai6_document_extract(AI6DocumentExtractIn(
                extension="csv", content_base64="%%%not-base64%%%"
            ))

    def test_document_extraction_is_invoked_by_assessment(self):
        result = build_ai6_assessment(AI6AssessmentIn(
            task="Извлеки текст из CSV",
            document_extract=AI6DocumentExtractIn(
                extension="csv", content_base64="YSxiCjEsMg=="
            ),
        ))
        self.assertEqual(result["checks"][0]["adapter_id"], "offline_document_text_extraction")
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["memory_write"])

    def test_autonomy_adapter_only_previews_eligibility_and_blocks_gated_dependencies(self):
        review = AI6AutonomyReviewIn(steps=[
            AI6AutonomyStepIn(number=1, description="Подготовить ответ", capability="conversation"),
            AI6AutonomyStepIn(number=2, description="Изменить production", capability="coding", requires_confirmation=True),
            AI6AutonomyStepIn(number=3, description="Продолжить после изменения", capability="conversation", depends_on=[2]),
            AI6AutonomyStepIn(number=4, description="Неизвестный модуль", capability="collective"),
        ])
        result = build_ai6_autonomy_review(review)
        self.assertEqual(result["adapter_id"], "execution_eligibility_review")
        self.assertEqual([item["number"] for item in result["ready_steps"]], [1])
        self.assertEqual([item["step_number"] for item in result["blocked_steps"]], [2, 3, 4])
        self.assertFalse(result["execution"]["tools_executed"])
        self.assertFalse(result["execution"]["code_execution"])
        self.assertFalse(result["execution"]["external_actions"])
        self.assertFalse(result["execution"]["production_changes"])
        with self.assertRaises(ValueError):
            AI6AutonomyReviewIn(steps=[
                AI6AutonomyStepIn(number=1, description="A", capability="conversation"),
                AI6AutonomyStepIn(number=1, description="B", capability="conversation"),
            ])

    def test_autonomy_review_is_invoked_by_assessment_without_execution(self):
        result = build_ai6_assessment(AI6AssessmentIn(
            task="Проверь безопасное выполнение плана",
            autonomy_review=AI6AutonomyReviewIn(steps=[
                AI6AutonomyStepIn(number=1, description="Ответить", capability="conversation")
            ]),
        ))
        self.assertEqual(result["checks"][0]["adapter_id"], "execution_eligibility_review")
        self.assertFalse(result["execution"]["external_actions"])
        self.assertFalse(result["execution"]["code_execution"])

    def test_creativity_adapter_is_deterministic_bounded_and_provider_free(self):
        request = AI6CreativityIn(count=5, seed=41)
        first = build_ai6_creativity("Разработать варианты архитектуры", request)
        second = build_ai6_creativity("Разработать варианты архитектуры", request)
        self.assertEqual(first["adapter_id"], "creative_exploration_batch")
        self.assertEqual(first["batch"], second["batch"])
        self.assertEqual(first["batch"]["batch_size"], 5)
        self.assertEqual(first["batch"]["model_provider_called"], False)
        self.assertEqual(first["execution"]["provider_calls"], 0)
        self.assertFalse(first["execution"]["model_weights_changed"])
        self.assertFalse(first["execution"]["memory_write"])
        self.assertFalse(first["execution"]["production_changes"])
        with self.assertRaises(ValueError):
            AI6CreativityIn(count=21, seed=41)

    def test_creativity_adapter_is_invoked_by_assessment(self):
        result = build_ai6_assessment(AI6AssessmentIn(
            task="Придумай новые варианты архитектуры",
            creativity=AI6CreativityIn(count=3, seed=7),
        ))
        self.assertEqual(len(result["checks"]), 1)
        self.assertEqual(result["checks"][0]["adapter_id"], "creative_exploration_batch")
        self.assertEqual(result["checks"][0]["result"]["batch"]["batch_size"], 3)
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["memory_write"])

    def test_all_ten_faculties_are_registered_once(self):
        result = ai6_status()
        self.assertEqual(result["faculty_count"], 10)
        self.assertEqual(len({item["id"] for item in FACULTIES}), 10)
        self.assertEqual(result["rollout"], "staged")
        self.assertEqual(result["existing_domain_count"], 25)
        coverage = result["canonical_adapter_coverage"]
        self.assertEqual(coverage["faculties_with_registered_adapters"], 10)
        self.assertEqual(coverage["faculties_total"], 10)
        self.assertEqual(coverage["adapter_count"], 12)
        self.assertTrue(coverage["all_faculties_covered"])
        self.assertEqual(coverage["adapter_ids"], sorted(_ for faculty in result["faculties"] for _ in faculty["integration_gate"]["adapter_ids"]))
        self.assertIn("explicit typed AI6 assessment payload", coverage["basis"])
        rollout = result["canonical_rollout"]
        self.assertEqual([stage["stage"] for stage in rollout["stages"]], [0, 1, 2, 3])
        self.assertEqual(rollout["stages"][1]["status"], "completed")
        self.assertEqual(rollout["stages"][1]["implemented_adapter_ids"], coverage["adapter_ids"])
        self.assertEqual(rollout["stages"][2]["status"], "pending_ci_evidence")
        self.assertFalse(rollout["stages"][2]["all_implemented_adapters_validated"])
        self.assertEqual(rollout["stages"][2]["validated_adapter_ids"], [])
        self.assertEqual(rollout["stages"][2]["declared_contract_test_ids"], coverage["adapter_ids"])
        self.assertEqual(rollout["stages"][2]["ci_validation_status"], "not_attached_to_runtime_status")
        self.assertEqual(rollout["stages"][3]["status"], "not_started")
        self.assertTrue(rollout["stages"][3]["requires_explicit_approval"])
        gates = result["rollout_gates"]
        self.assertEqual([gate["stage"] for gate in gates], [0, 1, 2, 3])
        self.assertEqual([gate["status"] for gate in gates], ["active", "completed", "pending_ci_evidence", "not_started"])
        self.assertEqual(gates[1]["faculties_with_registered_adapters"], coverage["faculties_with_registered_adapters"])
        self.assertEqual(gates[1]["adapter_count_current"], coverage["adapter_count"])
        self.assertEqual(gates[1]["current_adapter_coverage"], coverage)
        self.assertEqual(gates[1]["latest_adapter_coverage"], coverage)
        self.assertEqual(gates[2]["validation_scope"], "declared_contract_tests_only")
        for faculty in result["faculties"]:
            gate = faculty["integration_gate"]
            self.assertEqual(gate["adapter_ids"], gate["adapter_ids_current"])
            self.assertFalse(gate["automatic_chat_execution"])
            if faculty["id"] == "collective":
                self.assertEqual(gate["stage"], "typed_adapter_implemented")
                self.assertTrue(gate["adapter_registered"])
                self.assertTrue(gate["implementation_available"])
                self.assertTrue(gate["contract_tests_declared"])
                self.assertEqual(gate["contract_test_status"], "declared_not_ci_verified")
                self.assertFalse(gate["runtime_invocation_verified"])
                self.assertEqual(gate["runtime_invocation_status"], "not_observed")
                self.assertEqual(gate["adapter_ids"], ["collective_role_decomposition"])
            else:
                self.assertEqual(gate["stage"], "typed_adapter_implemented")
                self.assertTrue(gate["adapter_registered"])
                self.assertTrue(gate["implementation_available"])
                self.assertTrue(gate["contract_tests_declared"])
                self.assertEqual(gate["contract_test_status"], "declared_not_ci_verified")
                self.assertFalse(gate["runtime_invocation_verified"])
                self.assertEqual(gate["runtime_invocation_status"], "not_observed")
                self.assertEqual(gate["invocation_scope"], "explicit_ai6_assess_or_coordinate_payload")
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["memory_write"])

    def test_faculties_reuse_existing_modules_without_claiming_independent_models(self):
        result = ai6_status()
        self.assertTrue(all(item["available_existing_modules"] for item in result["faculties"]))
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["automatic_self_modification"])
        collective = next(item for item in result["faculties"] if item["id"] == "collective")
        self.assertIn("не являются независимыми экспертами", collective["purpose"])
        self.assertEqual(collective["integration_gate"]["stage"], "typed_adapter_implemented")
        self.assertTrue(collective["integration_gate"]["adapter_registered"])
        self.assertFalse(collective["integration_gate"]["runtime_invocation_verified"])
        self.assertEqual(
            collective["integration_gate"]["promotion_requirements"],
            ["typed_adapter_contract", "isolated_contract_tests", "quality_and_safety_evaluation"],
        )

    def test_memory_adapter_uses_explicit_session_scope_and_disables_access_writes(self):
        from unittest.mock import patch

        expected = {
            "items": [{"id": "m1", "content": "VERSAL is an iPhone project", "is_verified_fact": False}],
            "count": 1,
            "scope": "single_session",
            "model_trained": False,
        }
        with patch("backend.app.versal_ai6.retrieve_memories", return_value=expected) as retrieve:
            result = build_ai6_memory_retrieval(
                AI6MemoryQueryIn(
                    session_id="u1.owner.0123456789abcdef0123456789abcdef.signature",
                    query="VERSAL iPhone",
                    limit=4,
                    max_chars=900,
                )
            )
        search = retrieve.call_args.args[0]
        self.assertEqual(search.session_id, "u1.owner.0123456789abcdef0123456789abcdef.signature")
        self.assertEqual(search.query, "VERSAL iPhone")
        self.assertEqual(search.limit, 4)
        self.assertEqual(retrieve.call_args.kwargs, {"record_access": False})
        self.assertEqual(result["adapter_id"], "session_memory_retrieval")
        self.assertEqual(result["result"], expected)
        self.assertTrue(result["execution"]["memory_read"])
        self.assertFalse(result["execution"]["memory_write"])
        self.assertFalse(result["execution"]["access_analytics_write"])
        self.assertFalse(result["execution"]["provider_calls"])

    def test_memory_adapter_route_is_registered_and_requires_session_scoped_body(self):
        route = next(item for item in router.routes if item.path == "/v1/cognition/ai6/memory/retrieve")
        self.assertIn("POST", route.methods)
        self.assertIn("auth", str(route.dependencies[0].dependency))

    def test_context_adapter_reuses_companion_context_without_memory_writes(self):
        from unittest.mock import patch

        expected_context = (
            "PERSISTENT COMPANION CONTEXT — VERIFIED SESSION DATA\\n"
            '{"session_scope":"current_verified_session_only","tasks":[]}'
        )
        with patch("backend.app.versal_ai6.build_companion_context", return_value=expected_context) as build:
            result = build_ai6_context_retrieval(
                AI6ContextQueryIn(
                    session_id="u1.owner.0123456789abcdef0123456789abcdef.signature",
                    message="Продолжи проект VERSAL",
                    max_chars=5000,
                )
            )
        self.assertEqual(build.call_args.args, (
            "u1.owner.0123456789abcdef0123456789abcdef.signature",
            "Продолжи проект VERSAL",
        ))
        self.assertEqual(build.call_args.kwargs, {
            "max_chars": 5000,
            "record_memory_access": False,
        })
        self.assertEqual(result["adapter_id"], "session_context_retrieval")
        self.assertEqual(result["module"], "companion_context.build_companion_context")
        self.assertEqual(result["context"], expected_context)
        self.assertEqual(result["context_chars"], len(expected_context))
        self.assertFalse(result["execution"]["memory_write"])
        self.assertFalse(result["execution"]["access_analytics_write"])
        self.assertEqual(result["execution"]["provider_calls"], 0)

    def test_context_adapter_route_is_registered_and_authenticated(self):
        route = next(item for item in router.routes if item.path == "/v1/cognition/ai6/context/retrieve")
        self.assertIn("POST", route.methods)
        self.assertIn("auth", str(route.dependencies[0].dependency))

    def test_ten_faculties_cover_all_25_registered_domains(self):
        from backend.app.cognitive_architecture import CORES

        registered = {item["key"] for item in CORES}
        covered = {domain for faculty in FACULTIES for domain in faculty["domains"]}
        self.assertEqual(covered, registered)
        science = next(item for item in FACULTIES if item["id"] == "science")
        self.assertIn("software_engineering", science["domains"])
        self.assertIn("engineering_workbench", science["modules"])
        self.assertIn("project_workspaces", science["modules"])

    def test_english_software_engineering_task_routes_to_science_faculty(self):
        result = build_ai6_plan("Debug the software and test the code.")
        science = next(item for item in result["active_faculties"] if item["id"] == "science")
        self.assertIn("software_engineering", science["matched_domains"])
        self.assertFalse(result["execution"]["tools_executed"])
        self.assertEqual(result["execution"]["provider_calls"], 0)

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

    def test_typed_reasoning_adapter_invokes_existing_math_and_logic_modules(self):
        from backend.app.formal_logic import LogicCheckIn
        from backend.app.reasoning_lab import CalculateIn, ExpressionIn

        body = AI6AssessmentIn(
            task="Проверь вычисление и логический вывод.",
            calculations=CalculateIn(
                variables={"x": 2.0},
                expressions=[ExpressionIn(expression="x * 3", expected=6.0)],
            ),
            logic=LogicCheckIn(
                premises=["A", "implies(A, B)"],
                conclusion="B",
            ),
        )
        result = build_ai6_assessment(body)
        self.assertEqual(result["execution"]["typed_adapters_invoked"], 2)
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertEqual(result["checks"][0]["module"], "reasoning_lab.calculate")
        self.assertEqual(result["checks"][0]["result"]["results"][0]["status"], "calculated")
        self.assertTrue(result["checks"][0]["result"]["results"][0]["expected_match"])
        self.assertEqual(result["checks"][1]["module"], "formal_logic.check_entailment")
        self.assertEqual(result["checks"][1]["result"]["verdict"], "entailed")
        self.assertFalse(result["execution"]["external_actions"])

    def test_typed_reasoning_adapter_returns_counterexample_for_invalid_inference(self):
        from backend.app.formal_logic import LogicCheckIn

        body = AI6AssessmentIn(
            task="Проверь логический вывод.",
            logic=LogicCheckIn(premises=["A"], conclusion="B"),
        )
        result = build_ai6_assessment(body)
        logic = result["checks"][0]["result"]
        self.assertEqual(logic["verdict"], "not_entailed")
        self.assertEqual(logic["counterexample"], {"A": True, "B": False})

    def test_quality_synthesis_keeps_medium_observer_signals_informational(self):
        from backend.app.versal_ai6 import build_ai6_quality_summary

        quality = build_ai6_quality_summary([{
            "adapter_id": "chat_post_generation_meta_observer",
            "module": "omni_intelligence.observe_outputs",
            "status": "completed",
            "result": {
                "review_priority": "medium",
                "flags": [
                    "single_provider_only",
                    "no_source_language:versal-core",
                    "no_explicit_uncertainty_marker:versal-core",
                ],
            },
        }], "normal")
        self.assertEqual(quality["quality_status"], "limited")
        self.assertFalse(quality["human_review_required"])
        self.assertEqual(quality["warning_codes"], [])
        self.assertEqual(len(quality["informational_signals"]), 3)

    def test_quality_synthesis_escalates_high_observer_priority(self):
        from backend.app.versal_ai6 import build_ai6_quality_summary

        quality = build_ai6_quality_summary([{
            "adapter_id": "chat_post_generation_meta_observer",
            "module": "omni_intelligence.observe_outputs",
            "status": "completed",
            "result": {
                "review_priority": "high",
                "flags": ["human_review_required_by_risk_level"],
            },
        }], "high")
        self.assertEqual(quality["quality_status"], "review_required")
        self.assertTrue(quality["human_review_required"])
        self.assertIn("meta_observer_high_priority", quality["warning_codes"])
        self.assertIn(
            "meta_observer:human_review_required_by_risk_level",
            quality["warning_codes"],
        )

    def test_quality_synthesis_flags_non_entailed_logic_without_confidence_score(self):
        from backend.app.formal_logic import LogicCheckIn

        result = build_ai6_assessment(AI6AssessmentIn(
            task="Проверь, следует ли вывод из посылки.",
            logic=LogicCheckIn(premises=["A"], conclusion="B"),
        ))
        quality = result["quality_review"]
        self.assertEqual(quality["quality_status"], "review_required")
        self.assertTrue(quality["human_review_required"])
        self.assertIn("not_entailed", quality["logical_verdicts"])
        self.assertIn("logical_conclusion_not_entailed", quality["warning_codes"])
        self.assertEqual(quality["confidence"]["status"], "not_computed")
        self.assertFalse(quality["factual_verification"]["claims_independently_verified"])
        self.assertEqual(quality["execution"]["provider_calls"], 0)

    def test_quality_synthesis_surfaces_epistemic_temporal_conflicts(self):
        from backend.app.versal_ai6 import AI6EpistemicAuditIn

        result = build_ai6_assessment(AI6AssessmentIn(
            task="Проверь конфликтующие записи.",
            epistemic_audit=AI6EpistemicAuditIn(
                observations=[{"evidence": "observed"}],
                facts=[
                    {
                        "fact_key": "service_status",
                        "fact_value": "active",
                        "status": "active",
                        "valid_from": "2026-01-01T00:00:00Z",
                        "evidence": "observed",
                    },
                    {
                        "fact_key": "service_status",
                        "fact_value": "inactive",
                        "status": "confirmed",
                        "valid_from": "2026-01-02T00:00:00Z",
                        "evidence": "source_supported",
                    },
                ],
            ),
        ))
        quality = result["quality_review"]
        self.assertEqual(quality["quality_status"], "review_required")
        self.assertIn("epistemic_temporal_conflict", quality["warning_codes"])
        self.assertEqual(len(quality["epistemic"]["temporal_conflicts"]), 1)
        self.assertEqual(
            quality["epistemic"]["evidence_label_counts"]["observations"]["observed"],
            1,
        )
        self.assertFalse(quality["factual_verification"]["performed"])

    def test_quality_synthesis_reports_clean_adapter_run_as_limited_not_verified(self):
        from backend.app.formal_logic import LogicCheckIn

        result = build_ai6_assessment(AI6AssessmentIn(
            task="Проверь корректный вывод.",
            logic=LogicCheckIn(
                premises=["A", "implies(A, B)"],
                conclusion="B",
            ),
        ))
        quality = result["quality_review"]
        self.assertEqual(quality["quality_status"], "limited")
        self.assertFalse(quality["human_review_required"])
        self.assertEqual(quality["adapter_counts"]["completed"], 1)
        self.assertEqual(quality["logical_verdicts"], ["entailed"])
        self.assertEqual(quality["confidence"]["status"], "not_computed")
        self.assertFalse(quality["factual_verification"]["claims_independently_verified"])
        self.assertTrue(quality["synthesis"]["performed"])
        self.assertFalse(quality["synthesis"]["natural_language_claim_generation"])

    def test_quality_synthesis_surfaces_rejected_adapter(self):
        result = build_ai6_assessment(AI6AssessmentIn(
            task="Проверь циклический план.",
            dependency_steps=[
                {"description": "Шаг A", "depends_on": [2]},
                {"description": "Шаг B", "depends_on": [1]},
            ],
        ))
        quality = result["quality_review"]
        self.assertEqual(quality["adapter_counts"]["rejected"], 1)
        self.assertEqual(quality["quality_status"], "review_required")
        self.assertIn("adapter_rejected", quality["warning_codes"])
        self.assertTrue(quality["human_review_required"])

    def test_typed_reasoning_adapter_requires_at_least_one_check(self):
        body = AI6AssessmentIn(task="Проверь аргумент.")
        with self.assertRaisesRegex(ValueError, "at_least_one_reasoning_check_required"):
            build_ai6_assessment(body)

    def test_opt_in_coordinated_assessment_runs_safe_default_routing(self):
        result = build_ai6_coordinated_assessment(
            AI6AssessmentIn(task="Проверь архитектуру, риски и влияние на пользователя.")
        )
        self.assertEqual(len(result["checks"]), 1)
        check = result["checks"][0]
        self.assertEqual(check["adapter_id"], "collective_role_decomposition")
        self.assertEqual(check["status"], "completed")
        self.assertEqual([item["role"] for item in check["result"]["roles"]], [
            "technical", "risk", "user_impact"
        ])
        selected = {item["key"] for item in check["result"]["routing"]["selected_cores"]}
        self.assertIn("safety", selected)
        self.assertIn("governance", selected)
        self.assertFalse(check["result"]["synthesis_performed"])
        self.assertTrue(result["coordination"]["automatic_default_routing"])
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["external_actions"])
        self.assertFalse(result["execution"]["memory_write"])
        self.assertFalse(result["execution"]["production_changes"])

    def test_opt_in_coordinated_assessment_preserves_explicit_perspectives(self):
        result = build_ai6_coordinated_assessment(AI6AssessmentIn(
            task="Проверь риск.",
            collective_review=AI6CollectiveReviewIn(perspectives=["risk"]),
        ))
        self.assertEqual([item["role"] for item in result["checks"][0]["result"]["roles"]], ["risk"])
        self.assertFalse(result["coordination"]["automatic_default_routing"])

    def test_strategic_adapter_orders_dependencies_before_dependents(self):
        body = AI6AssessmentIn(
            task="Проверь порядок этапов стратегии.",
            dependency_steps=[
                {"description": "Опубликовать результат", "depends_on": [2]},
                {"description": "Подготовить анализ"},
            ],
        )
        result = build_ai6_assessment(body)
        check = result["checks"][0]
        self.assertEqual(check["adapter_id"], "dependency_plan_validation")
        self.assertEqual(check["status"], "completed")
        steps = check["result"]["steps"]
        self.assertEqual([step["description"] for step in steps], ["Подготовить анализ", "Опубликовать результат"])
        self.assertEqual(steps[1]["depends_on"], [1])
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["external_actions"])

    def test_strategic_adapter_rejects_dependency_cycles_without_execution(self):
        body = AI6AssessmentIn(
            task="Проверь циклический план.",
            dependency_steps=[
                {"description": "Шаг A", "depends_on": [2]},
                {"description": "Шаг B", "depends_on": [1]},
            ],
        )
        result = build_ai6_assessment(body)
        check = result["checks"][0]
        self.assertEqual(check["adapter_id"], "dependency_plan_validation")
        self.assertEqual(check["status"], "rejected")
        self.assertIn("цикл", check["error"])
        self.assertFalse(result["execution"]["external_actions"])

    def test_meta_observer_adapter_audits_without_provider_calls(self):
        body = AI6AssessmentIn(
            task="Проверь качество ответа и необходимость дополнительной проверки.",
            meta_reviews=[
                {
                    "provider": "local",
                    "status": "completed",
                    "answer": "Это короткий ответ без проверяемых источников.",
                },
                {"provider": "remote", "status": "completed", "answer": "Другой ответ с альтернативным объяснением."},
                {"provider": "fallback", "status": "failed", "answer": ""},
            ],
            review_stakes="high",
        )
        result = build_ai6_assessment(body)
        check = next(item for item in result["checks"] if item["adapter_id"] == "meta_output_audit")
        audit = check["result"]
        self.assertEqual(check["module"], "omni_intelligence.observe_outputs")
        self.assertEqual(check["comparison_module"], "omni_intelligence.compare_outputs")
        self.assertEqual(audit["review_priority"], "high")
        comparison = audit["cross_output_comparison"]
        self.assertEqual(comparison["decision"], "human_review")
        self.assertEqual(comparison["completed_provider_count"], 2)
        self.assertEqual(len(comparison["pairwise_similarity"]), 1)
        self.assertEqual(comparison["disagreement_signal"], "compare_pairwise_similarity_and_full_answers")
        self.assertIn("не подтверждает истинность", comparison["reason"])
        self.assertEqual(len(audit["comparison_limitations"]), 3)
        self.assertIn("provider_failures", audit["flags"])
        self.assertIn("human_review_required_by_risk_level", audit["flags"])
        self.assertEqual(audit["signals"][0]["source_verification"], "not_performed")
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["external_actions"])
        self.assertFalse(result["execution"]["memory_write"])

    def test_meta_observer_adapter_rejects_unbounded_or_invalid_review_input(self):
        from pydantic import ValidationError

        with self.assertRaises(ValidationError):
            AI6AssessmentIn(
                task="Проверь ответ.",
                meta_reviews=[{"provider": "local", "status": "unknown", "answer": "x"}],
            )
        with self.assertRaises(ValidationError):
            AI6AssessmentIn(
                task="Проверь ответ.",
                meta_reviews=[
                    {"provider": "local", "status": "completed", "answer": "x"}
                    for _ in range(7)
                ],
            )

    def test_scientific_adapter_runs_reproducible_scenarios_without_persistence(self):
        body = AI6AssessmentIn(
            task="Смоделируй выручку и сравни сценарий роста цены.",
            scientific_model={
                "variables": {"price": 10, "units": 5},
                "outputs": {"revenue": "price * units"},
                "scenarios": [{"name": "price_up", "overrides": {"price": 12}}],
                "actuals": {"revenue": 48},
            },
        )
        result = build_ai6_assessment(body)
        check = next(item for item in result["checks"] if item["adapter_id"] == "scientific_scenario_model")
        self.assertEqual(check["status"], "completed")
        model = check["result"]
        self.assertEqual(model["baseline"]["revenue"], 50)
        self.assertEqual(model["scenarios"][0]["predictions"]["revenue"], 60)
        self.assertEqual(model["fit_metrics"]["mae"], 2)
        self.assertTrue(model["deterministic"])
        self.assertFalse(model["persisted"])
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["external_actions"])
        self.assertFalse(result["execution"]["memory_write"])

    def test_scientific_adapter_rejects_unsafe_formula_without_execution(self):
        body = AI6AssessmentIn(
            task="Проверь безопасность формулы.",
            scientific_model={
                "variables": {"x": 1},
                "outputs": {"bad": "__import__('os')"},
            },
        )
        result = build_ai6_assessment(body)
        check = next(item for item in result["checks"] if item["adapter_id"] == "scientific_scenario_model")
        self.assertEqual(check["status"], "rejected")
        self.assertEqual(check["module"], "scientific_lab._evaluate_outputs")
        self.assertFalse(result["execution"]["code_execution"])
        self.assertFalse(result["execution"]["external_actions"])

    def test_epistemic_adapter_detects_causal_cycles_and_orphan_relations(self):
        body = AI6AssessmentIn(
            task="Проверь структуру причинно-следственной модели.",
            epistemic_audit={
                "relations": [
                    {"source_id": "a", "target_id": "b", "relation_type": "causes", "evidence": "hypothesis", "confidence": 0.6},
                    {"source_id": "b", "target_id": "a", "relation_type": "triggers", "evidence": "assumption", "confidence": 0.3},
                    {"source_id": "a", "target_id": "missing", "relation_type": "precedes", "evidence": "observed", "confidence": 0.8},
                ],
                "entity_ids": ["a", "b"],
            },
        )
        result = build_ai6_assessment(body)
        check = next(item for item in result["checks"] if item["adapter_id"] == "epistemic_integrity_audit")
        audit = check["result"]
        self.assertEqual(check["module"], "epistemic_audit.build_epistemic_summary")
        self.assertGreaterEqual(audit["structural_diagnostics"]["declared_cycle_count"], 1)
        self.assertEqual(audit["structural_diagnostics"]["orphan_relations"], 1)
        self.assertFalse(audit["epistemic_policy"]["claims_independently_verified"])
        self.assertFalse(audit["epistemic_policy"]["causation_inferred"])
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["memory_write"])

    def test_epistemic_adapter_detects_overlapping_temporal_conflicts(self):
        body = AI6AssessmentIn(
            task="Проверь противоречия временных фактов.",
            epistemic_audit={
                "facts": [
                    {"fact_key": "city", "fact_value": "Stockholm", "status": "active", "valid_from": "2026-01-01T00:00:00+00:00", "evidence": "observed"},
                    {"fact_key": "city", "fact_value": "Gothenburg", "status": "active", "valid_from": "2026-02-01T00:00:00+00:00", "evidence": "hypothesis"},
                ],
            },
        )
        result = build_ai6_assessment(body)
        audit = next(item for item in result["checks"] if item["adapter_id"] == "epistemic_integrity_audit")["result"]
        self.assertEqual(audit["temporal_conflicts"], [
            {"fact_key": "city", "competing_values": ["Stockholm", "Gothenburg"]}
        ])

    def test_genesis_adapter_builds_risk_gated_evolution_plan_without_execution(self):
        body = AI6AssessmentIn(
            task="Спроектируй безопасное самоулучшение системы.",
            genesis_plan={
                "objectives": ["Повысить качество проверки логических выводов"],
                "constraints": ["Не использовать платные API", "Не менять production автоматически"],
                "risk_level": "critical",
            },
        )
        result = build_ai6_assessment(body)
        check = next(item for item in result["checks"] if item["adapter_id"] == "genesis_evolution_plan")
        plan = check["result"]
        self.assertEqual(check["module"], "genesis_engine.build_genesis_plan")
        workstreams = {item["id"] for item in plan["workstreams"]}
        self.assertIn("reasoning", workstreams)
        self.assertIn("evolution", workstreams)
        self.assertIn("governance", workstreams)
        self.assertIn("G3A", {gate["id"] for gate in plan["gates"]})
        self.assertEqual(plan["execution_policy"]["provider_calls"], 0)
        self.assertFalse(plan["execution_policy"]["code_execution"])
        self.assertFalse(plan["execution_policy"]["production_changes"])
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["external_actions"])

    def test_genesis_adapter_rejects_oversized_plan_text(self):
        from pydantic import ValidationError

        with self.assertRaises(ValidationError):
            AI6AssessmentIn(
                task="Составь план.",
                genesis_plan={"objectives": ["x" * 501]},
            )

    def test_authenticated_api_routes_are_registered(self):
        paths = {route.path for route in router.routes}
        self.assertIn("/v1/cognition/ai6/status", paths)
        self.assertIn("/v1/cognition/ai6/plan", paths)
        self.assertIn("/v1/cognition/ai6/assess", paths)
        self.assertIn("/v1/cognition/ai6/coordinate", paths)


if __name__ == "__main__":
    unittest.main()
