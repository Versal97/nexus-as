import unittest
from unittest.mock import patch

from backend.app.omega_intelligence import (
    ExperimentGateIn, MissionIn, build_mission_plan,
    evaluate_experiment_gate, omega_status, review_candidate_answer, DeliberateIn,
    TransferEvaluationIn, AlgorithmCandidateIn, AlgorithmLabIn,
    evaluate_skill_transfer, run_algorithm_lab, recommend_omega_strategy,
    ResearchCycleIn, prepare_research_cycle, evaluate_research_cycle_candidate,
)
from backend.app.open_ended_intelligence import CandidateEvaluationIn
from backend.app.meta_learning import RecommendationIn
from backend.app.unified_core import router as unified_core_router


class OmegaIntelligenceTests(unittest.TestCase):
    def test_status_is_provider_free_and_governed(self):
        result = omega_status()
        self.assertEqual(result["engine"], "VERSAL OMEGA")
        self.assertEqual(result["provider_calls"], 0)
        self.assertFalse(result["automatic_code_execution"])
        self.assertFalse(result["automatic_model_weight_updates"])
        self.assertTrue(result["human_approval_required_for_changes"])
        self.assertIn("4", result["target_levels"])
        self.assertIn("5", result["target_levels"])

    def test_mission_plan_never_executes(self):
        result = build_mission_plan(MissionIn(
            objective="Исследовать устойчивое улучшение reasoning",
            domain="research",
            risk_level="high",
        ))
        self.assertTrue(result["plan_only"])
        self.assertFalse(result["execution_started"])
        self.assertFalse(result["governance"]["deployment"])
        self.assertTrue(result["steps"][-1]["requires_human_review"])
        self.assertGreaterEqual(len(result["steps"]), 6)

    def test_experiment_gate_requires_all_safety_and_quality_checks(self):
        good = evaluate_experiment_gate(ExperimentGateIn(
            baseline_score=70, candidate_score=75, direction="higher",
            independent_runs=3, evidence_refs=["benchmark://run-1"],
            safety_regressions=[], regression_tests_passed=True, reproducible=True,
        ))
        self.assertEqual(good["decision"], "candidate_for_human_review")
        self.assertFalse(good["automatic_promotion"])
        self.assertFalse(good["statistical_significance_claimed"])

        bad = evaluate_experiment_gate(ExperimentGateIn(
            baseline_score=70, candidate_score=75, direction="higher",
            independent_runs=1, evidence_refs=[], safety_regressions=["privacy"],
            regression_tests_passed=False, reproducible=False,
        ))
        self.assertEqual(bad["decision"], "not_eligible")
        self.assertFalse(all(bad["checks"].values()))

    def test_authenticated_api_routes_are_mounted_on_unified_core(self):
        routes = {route.path: route for route in unified_core_router.routes}
        expected = {
            "/v1/unified-core/omega/status",
            "/v1/unified-core/omega/plan",
            "/v1/unified-core/omega/experiment-gate",
            "/v1/unified-core/omega/deliberate",
            "/v1/unified-core/omega/transfer/evaluate",
            "/v1/unified-core/omega/transfer/matrix/evaluate",
            "/v1/unified-core/omega/robustness/distribution-shift/evaluate",
            "/v1/unified-core/omega/algorithm-lab",
            "/v1/unified-core/omega/learning/recommendation",
            "/v1/unified-core/omega/research-cycle",
            "/v1/unified-core/omega/research-cycle/evaluate",
            "/v1/unified-core/omega/research-cycle/run-benchmarks",
            "/v1/unified-core/omega/reproducibility/evaluate",
        }
        self.assertTrue(expected.issubset(routes))
        for path in expected:
            self.assertTrue(routes[path].dependant.dependencies)

    def test_omega_deliberation_uses_existing_meta_intelligence_roles(self):
        result = review_candidate_answer(DeliberateIn(
            task="Проверить инженерное решение",
            candidate_answer="Решение может быть полезным, но требует тестов.",
            evidence=["Тестовый отчёт содержит результаты."],
            stakes="high",
        ))
        self.assertEqual(result["integration"], "meta_intelligence.deliberate")
        self.assertFalse(result["execution_started"])
        self.assertTrue(result["human_review_required"])
        roles = result["review"].get("roles_executed", [])
        self.assertGreaterEqual(len(roles), 4)

    @patch("backend.app.omega_intelligence.record_observation")
    def test_cross_task_transfer_is_persisted_as_aggregate_only(self, record):
        record.return_value = {"id": "obs-1", "recorded": True, "model_weights_changed": False}
        result = evaluate_skill_transfer(TransferEvaluationIn(
            session_id="test-session", strategy_id="reasoning_v1",
            source_domain="math", target_domain="engineering",
            source_score=80, target_score=75, target_baseline_score=65,
            safety_score=95, independent_runs=5,
            dataset_fingerprint="dataset-2026-01",
            evaluation_batch_id="transfer-run-1",
        ), {"type": "user", "user_id": "tester"})
        self.assertEqual(result["status"], "positive_transfer")
        self.assertEqual(result["transfer_gain_points"], 10)
        self.assertEqual(result["source_skill_retention_percent"], 93.75)
        packet = result["experience_packet"]
        self.assertEqual(packet["artifact_status"], "candidate_for_human_review")
        self.assertFalse(packet["reusable_skill_created"])
        self.assertEqual(packet["reuse_status"], "blocked_pending_independent_holdout_validation")
        self.assertFalse(packet["quality_gates"]["caller_evidence_content_verified"])
        self.assertFalse(packet["quality_gates"]["holdout_independence_verified"])
        self.assertFalse(packet["raw_conversation_included"])
        self.assertFalse(packet["executable_code_included"])
        self.assertEqual(record.call_args.args[0].scores, {"accuracy": 75.0, "safety": 95.0})
        self.assertFalse(result["model_weights_changed"])
        record.assert_called_once()

    @patch("backend.app.omega_intelligence.record_observation")
    def test_experience_compiler_blocks_reuse_when_gain_is_below_threshold(self, record):
        record.return_value = {"id": "obs-2", "recorded": True}
        result = evaluate_skill_transfer(TransferEvaluationIn(
            session_id="test-session", strategy_id="reasoning_v1",
            source_domain="math", target_domain="engineering",
            source_score=80, target_score=66, target_baseline_score=65,
            minimum_transfer_gain=2, safety_score=95, independent_runs=5,
            dataset_fingerprint="dataset-2026-02",
            evaluation_batch_id="transfer-run-2",
        ), {"type": "user", "user_id": "tester"})
        self.assertEqual(result["experience_packet"]["artifact_status"], "diagnostic_only")
        self.assertFalse(result["experience_packet"]["quality_gates"]["minimum_transfer_gain_met"])
        self.assertFalse(result["experience_packet"]["reusable_skill_created"])
        self.assertFalse(result["model_weights_changed"])

    @patch("backend.app.omega_intelligence.record_observation")
    def test_experience_compiler_blocks_reuse_on_safety_regression(self, record):
        record.return_value = {"id": "obs-3", "recorded": True}
        result = evaluate_skill_transfer(TransferEvaluationIn(
            session_id="test-session", strategy_id="reasoning_v1",
            source_domain="math", target_domain="engineering",
            source_score=80, target_score=75, target_baseline_score=65,
            safety_score=69, independent_runs=5,
            dataset_fingerprint="dataset-2026-03",
            evaluation_batch_id="transfer-run-3",
        ), {"type": "user", "user_id": "tester"})
        self.assertEqual(result["experience_packet"]["artifact_status"], "diagnostic_only")
        self.assertFalse(result["experience_packet"]["quality_gates"]["safety_floor_met"])
        self.assertFalse(result["experience_packet"]["reusable_skill_created"])

    @patch("backend.app.omega_intelligence.record_observation")
    def test_algorithm_lab_ranks_and_finds_pareto_candidate(self, record):
        record.return_value = {"recorded": True}
        result = run_algorithm_lab(AlgorithmLabIn(
            session_id="test-session", dataset_fingerprint="multi-domain-v1",
            evaluation_batch_id="algo-run-1",
            candidates=[
                AlgorithmCandidateIn(strategy_id="balanced_v1",
                    domain_scores={"math": 85, "engineering": 82, "language": 84},
                    safety_score=95, efficiency_score=80, compute_cost=35, independent_runs=5),
                AlgorithmCandidateIn(strategy_id="fast_v1",
                    domain_scores={"math": 88, "engineering": 70, "language": 79},
                    safety_score=82, efficiency_score=96, compute_cost=20, independent_runs=5),
            ],
        ), {"type": "user", "user_id": "tester"})
        self.assertEqual(result["status"], "evaluated")
        self.assertEqual(len(result["candidates"]), 2)
        self.assertTrue(any(x["pareto_optimal"] for x in result["candidates"]))
        self.assertEqual(record.call_count, 2)
        self.assertFalse(result["model_weights_changed"])
        self.assertFalse(result["code_executed"])

    def test_algorithm_lab_rejects_non_comparable_domains(self):
        with patch("backend.app.omega_intelligence.record_observation") as record:
            with self.assertRaises(ValueError):
                run_algorithm_lab(AlgorithmLabIn(
                    session_id="test-session", dataset_fingerprint="multi-domain-v1",
                    evaluation_batch_id="algo-run-2",
                    candidates=[
                        AlgorithmCandidateIn(strategy_id="one",
                            domain_scores={"math": 80, "engineering": 80},
                            safety_score=90, efficiency_score=80, compute_cost=20, independent_runs=3),
                        AlgorithmCandidateIn(strategy_id="two",
                            domain_scores={"math": 80, "language": 80},
                            safety_score=90, efficiency_score=80, compute_cost=20, independent_runs=3),
                    ],
                ), {"type": "user", "user_id": "tester"})
            record.assert_not_called()

    @patch("backend.app.omega_intelligence.recommend_strategy")
    def test_meta_learning_recommendation_is_never_auto_promoted(self, recommend):
        recommend.return_value = {
            "status": "recommendation_ready",
            "recommended_strategy": {"strategy_id": "balanced_v1"},
            "promotion_allowed": False,
            "automatic_change": False,
        }
        result = recommend_omega_strategy(RecommendationIn(session_id="test-session"), {
            "type": "user", "user_id": "tester"
        })
        self.assertEqual(result["engine"], "VERSAL OMEGA META-LEARNING")
        self.assertFalse(result["automatic_strategy_change"])
        self.assertFalse(result["model_weights_changed"])
        self.assertTrue(result["human_review_required"])
        recommend.assert_called_once()

    def test_algorithm_lab_rejects_out_of_range_domain_scores(self):
        with self.assertRaises(ValueError):
            AlgorithmCandidateIn(strategy_id="bad_score",
                domain_scores={"math": 120, "engineering": 80},
                safety_score=90, efficiency_score=80, compute_cost=20, independent_runs=3)

    @patch("backend.app.omega_intelligence.open_ended.create_open_ended_cycle")
    @patch("backend.app.omega_intelligence.open_ended.record_open_ended_hypothesis")
    @patch("backend.app.omega_intelligence.open_ended.list_open_ended_hypotheses")
    @patch("backend.app.omega_intelligence.open_ended.build_next_open_ended_hypothesis")
    @patch("backend.app.omega_intelligence.open_ended.build_next_experiment_recommendation")
    @patch("backend.app.omega_intelligence.open_ended.build_open_ended_diagnostics")
    def test_research_cycle_reuses_existing_hypothesis_and_schedules_frontier(
        self, diagnostics, recommendation, next_hypothesis, history, record, create_cycle
    ):
        diagnostics.return_value = {"cycles_analyzed": 3, "hypothesis_count": 1, "dimensions_analyzed": 7}
        priority = {
            "dimension": "reasoning", "name": "Многошаговое рассуждение",
            "objective": "Проверять цепочки вывода", "observed_gap": "Недостаточно независимых доказательств",
            "reason": "collect_more_evidence",
        }
        recommendation.return_value = {"recommendation": priority}
        hypothesis = {"dimension": "reasoning", "pattern": "low_scores", "statement": "Проверяемая гипотеза"}
        next_hypothesis.return_value = {"hypothesis": hypothesis}
        history.return_value = {"items": [{
            "hypothesis_id": "hyp-1", "decision": "pending", "dimension": "reasoning",
            "pattern": "low_scores", "hypothesis": hypothesis,
        }]}
        create_cycle.return_value = {"cycle_id": "cycle-1", "status": "frontier_created"}
        result = prepare_research_cycle(ResearchCycleIn(session_id="session-1"))
        self.assertEqual(result["status"], "hypothesis_ready")
        self.assertEqual(result["hypothesis_record"]["hypothesis_id"], "hyp-1")
        self.assertEqual(result["cycle"]["cycle_id"], "cycle-1")
        self.assertEqual(len(result["candidate_designs"]), 3)
        self.assertTrue(result["candidate_designs_are_test_specs_only"])
        self.assertTrue(all(not item["executable_code_generated"] for item in result["candidate_designs"]))
        self.assertEqual(result["experiment_protocol"]["independent_holdout_minimum"], 4)
        self.assertFalse(result["execution"]["benchmark_tasks_executed"])
        self.assertFalse(result["execution"]["production_changed"])
        record.assert_not_called()

    @patch("backend.app.omega_intelligence.open_ended.create_open_ended_cycle")
    @patch("backend.app.omega_intelligence.open_ended.record_open_ended_hypothesis")
    @patch("backend.app.omega_intelligence.open_ended.list_open_ended_hypotheses")
    @patch("backend.app.omega_intelligence.open_ended.build_next_open_ended_hypothesis")
    @patch("backend.app.omega_intelligence.open_ended.build_next_experiment_recommendation")
    @patch("backend.app.omega_intelligence.open_ended.build_open_ended_diagnostics")
    def test_research_cycle_creates_durable_hypothesis_when_evidence_supports_one(
        self, diagnostics, recommendation, next_hypothesis, history, record, create_cycle
    ):
        diagnostics.return_value = {"cycles_analyzed": 1, "hypothesis_count": 1, "dimensions_analyzed": 7}
        recommendation.return_value = {"recommendation": {
            "dimension": "transfer", "name": "Перенос знаний",
            "objective": "Проверить перенос", "observed_gap": "Нужны новые тесты",
            "reason": "measured_weakness",
        }}
        hypothesis = {"dimension": "transfer", "pattern": "repeated_failures", "statement": "Проверить перенос навыка на независимую область."}
        next_hypothesis.return_value = {"hypothesis": hypothesis}
        history.return_value = {"items": []}
        record.return_value = {"hypothesis_id": "hyp-2", "hypothesis": hypothesis, "decision": "pending"}
        create_cycle.return_value = {"cycle_id": "cycle-2"}
        result = prepare_research_cycle(ResearchCycleIn(session_id="session-2"))
        self.assertEqual(result["hypothesis_record"]["hypothesis_id"], "hyp-2")
        record.assert_called_once_with("session-2")

    def test_research_cycle_does_not_invent_hypothesis_without_evidence(self):
        with patch("backend.app.omega_intelligence.open_ended.build_open_ended_diagnostics", return_value={
            "cycles_analyzed": 0, "hypothesis_count": 0, "dimensions_analyzed": 7
        }), patch("backend.app.omega_intelligence.open_ended.build_next_experiment_recommendation", return_value={
            "recommendation": {"dimension": "reasoning", "name": "Рассуждение",
                "objective": "Собрать baseline", "observed_gap": "Нет измерений", "reason": "collect_more_evidence"}
        }), patch("backend.app.omega_intelligence.open_ended.build_next_open_ended_hypothesis", return_value={
            "hypothesis": None
        }), patch("backend.app.omega_intelligence.open_ended.create_open_ended_cycle", return_value={
            "cycle_id": "cycle-3"
        }):
            result = prepare_research_cycle(ResearchCycleIn(session_id="session-3"))
        self.assertEqual(result["status"], "evidence_collection_required")
        self.assertIsNone(result["hypothesis"])
        self.assertFalse(result["execution"]["benchmark_tasks_executed"])

    @patch("backend.app.omega_intelligence.open_ended.evaluate_open_ended_candidate")
    def test_research_cycle_candidate_evaluation_reuses_persistent_gate(self, evaluate):
        evaluate.return_value = {
            "decision": "eligible_for_human_review",
            "evaluation_id": "evaluation-1",
            "hypothesis_id": "hypothesis-1",
            "execution": {"automatic_approval": False},
        }
        dev = [{"task_id": f"dev-{i}", "passed": True, "score": 0.6, "evidence": f"dev-evidence-{i}"} for i in range(4)]
        dev_candidate = [{"task_id": f"dev-{i}", "passed": True, "score": 0.7, "evidence": f"dev-candidate-{i}"} for i in range(4)]
        holdout = [{"task_id": f"holdout-{i}", "passed": True, "score": 0.6, "evidence": f"holdout-evidence-{i}"} for i in range(4)]
        holdout_candidate = [{"task_id": f"holdout-{i}", "passed": True, "score": 0.7, "evidence": f"holdout-candidate-{i}"} for i in range(4)]
        result = evaluate_research_cycle_candidate(CandidateEvaluationIn(
            session_id="session-1", dimension="reasoning",
            hypothesis_id="hypothesis-1",
            baseline=dev, candidate=dev_candidate,
            holdout_baseline=holdout, holdout_candidate=holdout_candidate,
        ))
        self.assertEqual(result["engine"], "VERSAL OMEGA RESEARCH CYCLE")
        self.assertEqual(result["research_cycle_integration"], "open_ended_candidate_evaluations+omega_evidence_ledger")
        self.assertFalse(result["automatic_approval"])
        self.assertFalse(result["model_weights_changed"])
        self.assertEqual(result["evidence_ledger"]["evidence_count"], 4)
        self.assertEqual(result["evidence_ledger"]["status"], "evidence_supports_claim")
        self.assertEqual(result["research_cycle_integration"], "open_ended_candidate_evaluations+omega_evidence_ledger")
        evaluate.assert_called_once()

    def test_lower_is_better_metric_is_supported(self):
        result = evaluate_experiment_gate(ExperimentGateIn(
            baseline_score=30, candidate_score=20, direction="lower",
            independent_runs=4, evidence_refs=["latency-benchmark"],
            regression_tests_passed=True, reproducible=True,
        ))
        self.assertEqual(result["improvement"], 10)
        self.assertEqual(result["decision"], "candidate_for_human_review")


class OmegaIntelligenceGenomeTests(unittest.TestCase):
    def test_genome_declares_all_ten_directions(self):
        from backend.app.omega_intelligence import build_intelligence_genome
        result = build_intelligence_genome([])
        expected = {
            "neurogenesis", "metamind", "knowledge_singularity",
            "cognitive_parliament", "worldforge", "axiom_engine",
            "experience_compiler", "sensorium", "discovery_engine",
            "intelligence_genome",
        }
        self.assertEqual(result["domain_count"], 10)
        self.assertEqual({item["id"] for item in result["domains"]}, expected)
        self.assertTrue(result["checks"]["all_ten_domains_declared"])

    def test_route_audit_reports_registration_without_claiming_end_to_end(self):
        from backend.app.omega_intelligence import CAPABILITY_GENOME, build_intelligence_genome
        routes = {route for domain in CAPABILITY_GENOME for route in domain["evidence_routes"]}
        result = build_intelligence_genome(routes)
        self.assertTrue(all(item["evidence"]["route_coverage"] == 1 for item in result["domains"]))
        self.assertTrue(all(item["end_to_end_verified"] is False for item in result["domains"]))
        self.assertEqual(result["checks"]["provider_calls"], 0)
        self.assertFalse(result["checks"]["production_modified"])
        self.assertFalse(result["checks"]["model_weights_changed"])

    def test_missing_routes_are_explicit(self):
        from backend.app.omega_intelligence import build_intelligence_genome
        result = build_intelligence_genome({"/v1/unified-core/omega/status"})
        neurogenesis = next(item for item in result["domains"] if item["id"] == "neurogenesis")
        self.assertEqual(neurogenesis["evidence"]["registered_routes"], [])
        self.assertEqual(len(neurogenesis["evidence"]["missing_routes"]), 2)
        self.assertEqual(neurogenesis["evidence"]["route_coverage"], 0)
        self.assertEqual(neurogenesis["registration_status"], "unregistered")
        self.assertEqual(result["registration_counts"]["unregistered"], 9)
        self.assertEqual(result["registration_counts"]["partially_registered"], 1)

    def test_partial_and_complete_route_registration_are_distinguished(self):
        from backend.app.omega_intelligence import CAPABILITY_GENOME, build_intelligence_genome
        domain = CAPABILITY_GENOME[0]
        partial = build_intelligence_genome({domain["evidence_routes"][0]})
        item = next(x for x in partial["domains"] if x["id"] == domain["id"])
        self.assertEqual(item["registration_status"], "partially_registered")
        self.assertEqual(item["evidence"]["registered_route_count"], 1)
        complete = build_intelligence_genome(set(domain["evidence_routes"]))
        item = next(x for x in complete["domains"] if x["id"] == domain["id"])
        self.assertEqual(item["registration_status"], "registered")
        self.assertEqual(item["evidence"]["route_coverage"], 1.0)
        self.assertEqual(complete["registered_route_count"], 2)
        self.assertGreater(complete["expected_route_count"], 2)

    def test_authenticated_genome_status_route_is_mounted(self):
        routes = {route.path: route for route in unified_core_router.routes}
        path = "/v1/unified-core/omega/genome/status"
        self.assertIn(path, routes)
        self.assertTrue(routes[path].dependant.dependencies)


if __name__ == "__main__":
    unittest.main()
