import unittest

from backend.app import advanced_intelligence as intelligence


class AdvancedIntelligenceTests(unittest.TestCase):
    def test_catalog_contains_the_seven_selected_domains(self):
        self.assertEqual(len(intelligence.DOMAINS), 7)
        self.assertEqual(
            {item["id"] for item in intelligence.DOMAINS},
            {
                "future_discovery",
                "robotics",
                "programming",
                "economics_finance",
                "engineering_technology",
                "artificial_intelligence",
                "brain_intelligence",
            },
        )

    def test_domain_relationships_reference_existing_domains(self):
        known = set(intelligence.DOMAIN_BY_ID)
        for domain in intelligence.DOMAINS:
            self.assertTrue(set(domain["related"]).issubset(known))
            self.assertNotIn(domain["id"], domain["related"])

    def test_learning_paths_only_use_known_domains(self):
        known = set(intelligence.DOMAIN_BY_ID)
        for path in intelligence.LEARNING_PATHS:
            self.assertTrue(set(path["domains"]).issubset(known))
            self.assertEqual(
                [step["domain"] for step in path["steps"]],
                path["domains"],
            )

    def test_domain_filter_returns_relevant_paths(self):
        paths = intelligence.get_learning_paths("robotics")
        self.assertTrue(paths)
        self.assertTrue(all("robotics" in path["domains"] for path in paths))

    def test_unknown_domain_is_rejected(self):
        with self.assertRaises(ValueError):
            intelligence.get_learning_paths("not-a-domain")

    def test_status_does_not_claim_live_research_or_training(self):
        status = intelligence.build_status()
        self.assertFalse(status["capabilities"]["live_research_ingestion"])
        self.assertFalse(status["capabilities"]["automatic_model_training"])
        self.assertTrue(status["capabilities"]["human_approval_required"])


if __name__ == "__main__":
    unittest.main()
