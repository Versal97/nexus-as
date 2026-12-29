import pathlib
import unittest
from pydantic import ValidationError

from backend.app.horizon_engine import HORIZONS, HorizonPlanIn, build_horizon_plan


ROOT = pathlib.Path(__file__).resolve().parents[2]


class CognitiveHorizonsTests(unittest.TestCase):
    def test_exactly_twenty_horizons_numbered_18_to_37(self):
        self.assertEqual(len(HORIZONS), 20)
        self.assertEqual([item["number"] for item in HORIZONS], list(range(18, 38)))
        self.assertEqual(len({item["id"] for item in HORIZONS}), 20)

    def test_plan_selects_relevant_horizons_and_mandatory_review(self):
        result = build_horizon_plan(HorizonPlanIn(
            objective="Провести исследование причинных связей и улучшить архитектуру",
            evidence=["проверенный набор данных"], constraints=["не менять production"],
        ))
        ids = {item["id"] for item in result["selected_horizons"]}
        self.assertIn("causal_intervention", ids)
        self.assertIn("evidence_provenance", ids)
        self.assertIn("adversarial_countermodel", ids)
        self.assertIn("verified_evolution_gate", ids)

    def test_empty_evidence_is_explicitly_flagged(self):
        result = build_horizon_plan(HorizonPlanIn(objective="Разработать новую систему"))
        self.assertIn("evidence_not_supplied", result["uncertainty_register"])

    def test_high_stakes_flags_human_review(self):
        result = build_horizon_plan(HorizonPlanIn(objective="Запуск системы", stakes="critical"))
        self.assertIn("independent_human_review_required", result["uncertainty_register"])
        self.assertTrue(result["execution_policy"]["human_approval_required"])

    def test_no_side_effects_or_provider_calls(self):
        result = build_horizon_plan(HorizonPlanIn(objective="Улучшить интеллект"))
        policy = result["execution_policy"]
        self.assertEqual(policy["provider_calls"], 0)
        self.assertFalse(policy["memory_writes"])
        self.assertFalse(policy["code_execution"])
        self.assertFalse(policy["external_actions"])
        self.assertFalse(policy["production_changes"])
        self.assertFalse(policy["automatic_approval"])

    def test_handoff_pipeline_is_ordered_and_gated(self):
        result = build_horizon_plan(HorizonPlanIn(objective="Построить интеллектуальную систему"))
        pipeline = result["handoff_pipeline"]
        self.assertEqual([item["stage"] for item in pipeline], list(range(1, 8)))
        self.assertEqual(pipeline[1]["endpoint"], "POST /v1/knowledge/research")
        self.assertEqual(pipeline[2]["status"], "human_gate")
        self.assertEqual(pipeline[3]["status"], "available_after_approval")
        self.assertEqual(pipeline[6]["status"], "human_gate")
        self.assertEqual(result["pipeline_execution"], "plan_only")
        endpoints = [item["endpoint"] for item in pipeline]
        self.assertIn("POST /v1/mind-forge/from-knowledge", endpoints[3])
        self.assertNotIn("research-cycle", " ".join(endpoints))

    def test_input_limits(self):
        with self.assertRaises(ValidationError):
            HorizonPlanIn(objective="ok")
        with self.assertRaises(ValidationError):
            HorizonPlanIn(objective="Valid objective", max_horizons=21)

 
class CognitiveHorizonsFrontendContractTests(unittest.TestCase):
    def test_frontend_uses_the_same_auth_keys_as_main_chat(self):
        script = (ROOT / "web" / "cognitive-horizons.js").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("storageGet('nexus_token')", app)
        self.assertIn("safeGet('nexus_token')", script)
        self.assertIn("safeGet('nexus_server')", script)
        self.assertNotIn("nexus_service_token", script)

    def test_frontend_renders_the_handoff_pipeline(self):
        script = (ROOT / "web" / "cognitive-horizons.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("renderPipeline(data.handoff_pipeline)", script)
        self.assertIn('id="horizonsPipeline"', page)
        self.assertIn("cognitive-horizons.js?v=2", page)
        service_worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("nexus-pwa-v244", service_worker)
        self.assertIn("'./cognitive-horizons.js?v=2'", service_worker)
        self.assertIn("knowledgeReview.id='horizonsKnowledgeReview'", script)
        self.assertIn("knowledgeLoad.id='horizonsKnowledgeLoad'", script)
        self.assertIn("/v1/knowledge/items?session_id=", script)
        self.assertIn("/decision", script)
        self.assertIn("Одобрить и добавить в память", script)
        self.assertIn("Отклонить материал", script)
        self.assertIn("data.next_stage===3", script)


if __name__ == "__main__":
    unittest.main()
