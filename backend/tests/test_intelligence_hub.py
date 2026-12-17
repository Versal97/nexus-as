import unittest

from backend.app.intelligence_hub import build_intelligence_overview


class IntelligenceHubTests(unittest.TestCase):
    def test_overview_reports_only_registered_routes(self):
        result = build_intelligence_overview({
            "/v1/chat",
            "/v1/reasoning/calculate",
            "/v1/cognition/status",
            "/v1/world-model/causal-hypotheses/{relation_id}/evaluations",
            "/v1/vision/observe",
            "/v1/consciousness/state",
            "/v1/consciousness/experiences",
            "/v1/consciousness/goals",
            "/v1/consciousness/goals/{goal_id}",
            "/v1/consciousness/analyze",
            "/v1/consciousness/analyses",
            "/v1/consciousness/forecast",
            "/v1/consciousness/forecasts",
            "/v1/consciousness/forecasts/calibration/report",
            "/v1/consciousness/timeline",
            "/v1/consciousness/forecasts/{forecast_id}/evaluate",
            "/v1/consciousness/forecasts/{forecast_id}/causal-hypotheses",
            "/v1/consciousness/forecasts/{forecast_id}/causal-hypotheses/{relation_id}",
            "/v1/self-awareness/status",
            "/v1/self-awareness/benchmark/live",
        })
        self.assertEqual(result["name"], "VERSAL INTELLIGENCE 3.0")
        self.assertEqual(result["count"], 13)
        items = {item["id"]: item for item in result["items"]}
        self.assertEqual(items["causal_reasoning"]["status"], "available")
        self.assertEqual(items["unified_cognition"]["status"], "available")
        self.assertEqual(items["perception"]["status"], "available")
        self.assertEqual(items["functional_self_model"]["status"], "available")
        self.assertIn("/v1/self-awareness/status", items["functional_self_model"]["registered_routes"])
        self.assertIn("/v1/self-awareness/benchmark/live", items["functional_self_model"]["registered_routes"])
        self.assertEqual(items["scientific_research"]["status"], "not_registered")
        self.assertTrue(items["scientific_research"]["missing_routes"])

    def test_overview_never_claims_uncontrolled_self_modification(self):
        result = build_intelligence_overview({"/v1/chat"})
        self.assertFalse(result["safety"]["automatic_model_weight_training"])
        self.assertFalse(result["safety"]["unreviewed_knowledge_promotion"])
        self.assertFalse(result["safety"]["unapproved_production_changes"])

    def test_partial_routes_are_reported_as_partial(self):
        result = build_intelligence_overview({"/v1/knowledge/research"})
        item = next(x for x in result["items"] if x["id"] == "scientific_research")
        self.assertEqual(item["status"], "partial")
        self.assertEqual(item["registered_routes"], ["/v1/knowledge/research"])


if __name__ == "__main__":
    unittest.main()
