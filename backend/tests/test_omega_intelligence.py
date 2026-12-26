import unittest

from backend.app.omega_intelligence import (
    ExperimentGateIn, MissionIn, build_mission_plan,
    evaluate_experiment_gate, omega_status, review_candidate_answer, DeliberateIn,
)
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

    def test_lower_is_better_metric_is_supported(self):
        result = evaluate_experiment_gate(ExperimentGateIn(
            baseline_score=30, candidate_score=20, direction="lower",
            independent_runs=4, evidence_refs=["latency-benchmark"],
            regression_tests_passed=True, reproducible=True,
        ))
        self.assertEqual(result["improvement"], 10)
        self.assertEqual(result["decision"], "candidate_for_human_review")


if __name__ == "__main__":
    unittest.main()
