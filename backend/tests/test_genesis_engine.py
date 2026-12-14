import unittest

from backend.app.genesis_engine import GenesisPlanIn, build_genesis_plan


class GenesisEngineTests(unittest.TestCase):
    def test_selects_relevant_workstreams_and_always_adds_governance(self):
        plan = build_genesis_plan(GenesisPlanIn(
            task="Improve reasoning and long-term memory for VERSAL",
            objectives=["Add independent verification"],
        ))
        ids = [item["id"] for item in plan["workstreams"]]
        self.assertIn("reasoning", ids)
        self.assertIn("memory", ids)
        self.assertIn("governance", ids)

    def test_general_task_gets_safe_default_path(self):
        plan = build_genesis_plan(GenesisPlanIn(task="Make the system better"))
        self.assertEqual(
            [item["id"] for item in plan["workstreams"]],
            ["reasoning", "knowledge", "governance"],
        )

    def test_high_risk_adds_enhanced_review_gate(self):
        plan = build_genesis_plan(GenesisPlanIn(
            task="Build an autonomous engineering evolution system",
            risk_level="critical",
        ))
        gate_ids = [item["id"] for item in plan["gates"]]
        self.assertIn("G3A", gate_ids)
        self.assertEqual(gate_ids.index("G3A"), 3)

    def test_absolute_intelligence_request_selects_advanced_workstreams(self):
        plan = build_genesis_plan(GenesisPlanIn(
            task=(
                "Build VERSAL meta-learning, scientific discovery, intelligence genome, "
                "model factory and benchmark laboratory"
            ),
            objectives=["Record experiments and compare model weights"],
        ))
        ids = {item["id"] for item in plan["workstreams"]}
        self.assertTrue({
            "meta_learning", "scientific_discovery", "genome",
            "model_factory", "benchmark", "governance",
        }.issubset(ids))

    def test_plan_never_executes_or_changes_production(self):
        plan = build_genesis_plan(GenesisPlanIn(
            task="Create agents and deploy a new model",
            constraints=["No production writes"],
        ))
        policy = plan["execution_policy"]
        self.assertFalse(policy["code_execution"])
        self.assertFalse(policy["external_actions"])
        self.assertFalse(policy["production_changes"])
        self.assertFalse(policy["automatic_merge_or_deploy"])
        self.assertTrue(policy["human_approval_required"])

    def test_outputs_are_bounded_and_keep_user_constraints(self):
        plan = build_genesis_plan(GenesisPlanIn(
            task="Research a new architecture",
            objectives=["Improve evaluation"],
            constraints=["No provider calls"],
        ))
        self.assertEqual(plan["constraints"], ["No provider calls"])
        self.assertLessEqual(len(plan["workstreams"]), len(plan["gates"]) + 8)


if __name__ == "__main__":
    unittest.main()
