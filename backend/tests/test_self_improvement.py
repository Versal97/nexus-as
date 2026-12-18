import unittest
from unittest.mock import patch
from backend.app import self_improvement


class SelfImprovementTests(unittest.TestCase):
    def test_failed_regression_holds_and_skips_evolution(self):
        failed = {"experiment": {"passed": 5, "total": 6, "score": 5 / 6},
                  "governor": {"decision": "hold_for_investigation"}}
        with patch.object(self_improvement, "run_governed_learning_cycle", return_value=failed), \
             patch.object(self_improvement, "run_evolution_cycle") as evolve, \
             patch.object(self_improvement, "connect") as connect:
            result = self_improvement.run_self_improvement_cycle("test-session")
        evolve.assert_not_called()
        connect.assert_called_once()
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["autonomy"]["automatic_production_promotion"])
        self.assertEqual(result["autonomy"]["provider_calls"], 0)

    def test_perfect_regression_generates_proposals_only(self):
        passed = {"experiment": {"passed": 6, "total": 6, "score": 1.0},
                  "governor": {"decision": "eligible_for_review"}}
        proposal = {"status": "completed", "created_count": 2,
                    "code_executed": False, "production_changed": False}
        with patch.object(self_improvement, "run_governed_learning_cycle", return_value=passed), \
             patch.object(self_improvement, "run_evolution_cycle", return_value=proposal) as evolve, \
             patch.object(self_improvement, "connect"):
            result = self_improvement.run_self_improvement_cycle("test-session")
        evolve.assert_called_once()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["evolution"]["created_count"], 2)
        self.assertFalse(result["autonomy"]["automatic_source_changes"])
        self.assertFalse(result["autonomy"]["automatic_model_training"])

    def test_status_reports_safe_autonomy_boundary(self):
        with patch.object(self_improvement, "connect") as connect:
            db = connect.return_value.__enter__.return_value
            db.execute.return_value.fetchone.side_effect = [{"n": 0}, None]
            result = self_improvement.self_improvement_status("test-session")
        self.assertTrue(result["capabilities"]["regression_testing"])
        self.assertFalse(result["capabilities"]["automatic_source_modification"])


if __name__ == "__main__":
    unittest.main()
