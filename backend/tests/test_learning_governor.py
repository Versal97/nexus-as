import unittest
from unittest.mock import patch

from backend.app import learning_evaluation as governor


class LearningGovernorTests(unittest.TestCase):
    def test_perfect_local_regression_is_only_eligible_for_review(self):
        report = governor.build_governor_report({"passed": 6, "total": 6, "score": 1.0})
        self.assertEqual(report["decision"], "eligible_for_review")
        self.assertFalse(report["automatic_promotion"])
        self.assertFalse(report["production_behavior_changed"])
        self.assertEqual(report["provider_calls"], 0)

    def test_failed_regression_halts_candidate_progression(self):
        report = governor.build_governor_report({"passed": 5, "total": 6, "score": 5 / 6})
        self.assertEqual(report["decision"], "hold_for_investigation")
        self.assertFalse(report["automatic_promotion"])

    def test_malformed_experiment_fails_closed(self):
        for experiment in (
            {},
            {"passed": True, "total": 6, "score": 1.0},
            {"passed": 7, "total": 6, "score": 1.0},
            {"passed": 6, "total": 6, "score": 1.1},
            {"passed": 6, "total": 0, "score": 1.0},
        ):
            with self.subTest(experiment=experiment):
                report = governor.build_governor_report(experiment)
                self.assertFalse(report["experiment_valid"])
                self.assertEqual(report["decision"], "hold_for_investigation")

    def test_cycle_uses_existing_local_suite_and_returns_governor_decision(self):
        experiment = {"experiment_id": 7, "passed": 6, "total": 6, "score": 1.0}
        with patch.object(governor, "run_learning_experiment", return_value=experiment) as run:
            result = governor.run_governed_learning_cycle(
                governor.EvaluationIn(session_id="test-session")
            )
        run.assert_called_once()
        self.assertEqual(result["experiment"]["experiment_id"], 7)
        self.assertEqual(result["governor"]["decision"], "eligible_for_review")


    def test_self_improvement_holds_and_skips_evolution_when_regression_fails(self):
        failed = {"experiment": {"passed": 5, "total": 6, "score": 5 / 6},
                  "governor": {"decision": "hold_for_investigation"}}
        with patch.object(governor, "run_governed_learning_cycle", return_value=failed) as cycle:
            with patch.object(governor, "run_evolution_cycle") as evolve:
                with patch.object(governor, "connect"):
                    result = governor.run_self_improvement_cycle("test-session")
        cycle.assert_called_once()
        evolve.assert_not_called()
        self.assertEqual(result["status"], "held")
        self.assertEqual(result["autonomy"]["provider_calls"], 0)
        self.assertFalse(result["autonomy"]["automatic_production_promotion"])

    def test_self_improvement_generates_proposals_only_after_perfect_regression(self):
        passed = {"experiment": {"passed": 6, "total": 6, "score": 1.0},
                  "governor": {"decision": "eligible_for_review"}}
        proposals = {"status": "completed", "created_count": 2,
                     "code_executed": False, "production_changed": False}
        with patch.object(governor, "run_governed_learning_cycle", return_value=passed):
            with patch.object(governor, "run_evolution_cycle", return_value=proposals) as evolve:
                with patch.object(governor, "connect"):
                    result = governor.run_self_improvement_cycle("test-session")
        evolve.assert_called_once()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["evolution"]["created_count"], 2)
        self.assertFalse(result["autonomy"]["automatic_source_changes"])
        self.assertFalse(result["autonomy"]["automatic_model_training"])


    def test_core_assessment_is_registry_backed_and_never_activates_providers(self):
        assessment = governor.build_core_assessment()
        self.assertEqual(assessment["source"], "declared_capability_registry")
        self.assertGreater(assessment["inventory"]["total"], 0)
        self.assertEqual(
            assessment["inventory"]["total"],
            len(assessment["capabilities"]),
        )
        self.assertEqual(assessment["provider_calls"], 0)
        self.assertFalse(assessment["automatic_source_changes"])
        self.assertFalse(assessment["automatic_provider_activation"])
        self.assertTrue(assessment["human_review_required_for_behavior_changes"])


if __name__ == "__main__":
    unittest.main()
