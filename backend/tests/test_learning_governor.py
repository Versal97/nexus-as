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
                governor.LearningCycleIn(session_id="test-session")
            )
        run.assert_called_once()
        self.assertEqual(result["experiment"]["experiment_id"], 7)
        self.assertEqual(result["governor"]["decision"], "eligible_for_review")


if __name__ == "__main__":
    unittest.main()
