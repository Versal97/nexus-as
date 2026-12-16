import unittest

from backend.app.superintelligence import (
    CAPABILITIES, CausalEdge, PlanTask, SuperAssessmentIn, _validate_causal_graph, assess, build_strategic_plan, evaluate_logic_expression,
)


class SuperintelligenceArchitectureTests(unittest.TestCase):
    def test_registry_contains_fourteen_named_capabilities_with_limits(self):
        self.assertEqual(len(CAPABILITIES), 14)
        self.assertEqual(len({item["id"] for item in CAPABILITIES}), 14)
        self.assertTrue(all(item["limitation"] for item in CAPABILITIES))

    def test_no_evidence_is_not_presented_as_verified(self):
        result = assess(SuperAssessmentIn(objective="Построить интеллектуальную систему"))
        self.assertEqual(result["decision"], "needs_evidence")
        self.assertEqual(result["uncertainty"], "high")
        self.assertTrue(result["evidence_assessment"]["missing_or_unverified"])

    def test_high_stakes_requires_human_review(self):
        result = assess(SuperAssessmentIn(
            objective="Оценить критическое решение", evidence=["Наблюдение"],
            stakes="critical",
        ))
        self.assertEqual(result["decision"], "human_review")

    def test_causal_graph_detects_cycle(self):
        result = _validate_causal_graph([
            CausalEdge(source="A", target="B"),
            CausalEdge(source="B", target="A"),
        ])
        self.assertTrue(result["has_cycle"])
        self.assertFalse(result["topological_order_available"])

    def test_causal_graph_accepts_acyclic_edges_but_does_not_claim_proof(self):
        result = _validate_causal_graph([
            CausalEdge(source="A", target="B", evidence="observed"),
            CausalEdge(source="B", target="C", evidence="hypothesis"),
        ])
        self.assertFalse(result["has_cycle"])
        self.assertEqual(result["evidence_levels"]["observed"], 1)
        self.assertIn("does not prove", result["interpretation"])

    def test_counterfactuals_are_reported_as_user_supplied_scenarios(self):
        result = assess(SuperAssessmentIn(
            objective="Сравнить планы",
            alternatives=[{"name":"A","description":"Первый план","expected_benefits":["Быстрее"],"risks":["Ошибка"]}],
        ))
        self.assertEqual(result["counterfactual_scenarios"][0]["risk_count"], 1)
        self.assertIn("not outcome predictions", result["counterfactual_scenarios"][0]["comparison_note"])

    def test_logic_engine_recognizes_tautology(self):
        result = evaluate_logic_expression("A OR NOT A")
        self.assertTrue(result["tautology"])
        self.assertTrue(result["satisfiable"])

    def test_logic_engine_recognizes_contradiction(self):
        result = evaluate_logic_expression("A AND NOT A")
        self.assertTrue(result["contradiction"])
        self.assertFalse(result["satisfiable"])

    def test_logic_engine_respects_implication_precedence(self):
        result = evaluate_logic_expression("A AND B -> A")
        self.assertTrue(result["tautology"])

    def test_logic_engine_returns_truth_table_when_requested(self):
        result = evaluate_logic_expression("(A AND B) OR C", include_truth_table=True)
        self.assertEqual(result["assignment_count"], 8)
        self.assertEqual(len(result["truth_table"]), 8)

    def test_logic_engine_rejects_malformed_expression(self):
        with self.assertRaises(ValueError):
            evaluate_logic_expression("A AND (B OR")

    def test_logic_engine_rejects_oversized_truth_table(self):
        expression = " AND ".join(f"V{i}" for i in range(9))
        with self.assertRaises(ValueError):
            evaluate_logic_expression(expression, include_truth_table=True)

    def test_strategic_planner_orders_dependencies(self):
        result = build_strategic_plan("Build system", [
            PlanTask(task_id="design", title="Design", duration_days=2),
            PlanTask(task_id="build", title="Build", duration_days=5, dependencies=["design"]),
            PlanTask(task_id="docs", title="Documentation", duration_days=3, dependencies=["design"]),
            PlanTask(task_id="release", title="Release", duration_days=1, dependencies=["build", "docs"]),
        ])
        self.assertEqual(result["estimated_duration_days"], 8)
        self.assertEqual(result["critical_path"], ["design", "build", "release"])

    def test_strategic_planner_rejects_dependency_cycle(self):
        with self.assertRaises(ValueError):
            build_strategic_plan("Cyclic", [
                PlanTask(task_id="a", title="A", dependencies=["b"]),
                PlanTask(task_id="b", title="B", dependencies=["a"]),
            ])

    def test_strategic_planner_rejects_unknown_dependency(self):
        with self.assertRaises(ValueError):
            build_strategic_plan("Unknown", [
                PlanTask(task_id="a", title="A", dependencies=["missing"]),
            ])

    def test_strategic_planner_calculates_risk_exposure(self):
        result = build_strategic_plan("Risk", [
            PlanTask(task_id="a", title="A", risk_probability=0.5, risk_impact=8),
        ])
        self.assertEqual(result["aggregate_risk_exposure"], 4.0)

    def test_governance_blocks_side_effects(self):
        result = assess(SuperAssessmentIn(objective="Проверить план"))
        self.assertFalse(result["governance"]["code_execution"])
        self.assertFalse(result["governance"]["model_training"])
        self.assertTrue(result["governance"]["human_approval_required"])

    def test_autonomous_discovery_is_registered_with_human_review_limit(self):
        item = next(item for item in CAPABILITIES if item["id"] == "autonomous_discovery")
        self.assertEqual(item["status"], "implemented_v1")
        self.assertIn("pending human review", item["limitation"])

    def test_continual_learning_registry_reflects_curated_data_gate_and_gpu_limit(self):
        item = next(item for item in CAPABILITIES if item["id"] == "continual_learning")
        self.assertEqual(item["status"], "partial")
        self.assertIn("consent-gated", item["basis"].casefold())
        self.assertIn("CUDA training environment", item["limitation"])
        self.assertIn("actual training run", item["limitation"])


if __name__ == "__main__":
    unittest.main()
