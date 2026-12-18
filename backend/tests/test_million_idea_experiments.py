import unittest

from backend.app.million_idea_experiments import (
    compare_paired_results,
    compare_with_holdout,
    plan_experiment_batch,
)


class MillionIdeaExperimentTests(unittest.TestCase):
    def test_batch_is_deterministic_and_bounded(self):
        first = plan_experiment_batch(100, 23)
        second = plan_experiment_batch(100, 23)
        self.assertEqual(first, second)
        self.assertEqual(first["batch_size"], 100)
        self.assertEqual(len({item["idea_id"] for item in first["items"]}), 100)
        self.assertFalse(first["model_weights_changed"])

    def test_batch_covers_all_cores_and_lenses_in_first_625(self):
        batch = plan_experiment_batch(625, 7)
        self.assertEqual(len({item["core_id"] for item in batch["items"]}), 25)
        self.assertEqual(len({item["validation_lens"] for item in batch["items"]}), 25)

    def test_invalid_batch_size_is_rejected(self):
        for count in (0, -1, 1001, True):
            with self.subTest(count=count), self.assertRaises(ValueError):
                plan_experiment_batch(count)

    def test_paired_results_detect_improvement(self):
        baseline = [
            {"task_id": f"t{i}", "passed": True, "score": 0.6}
            for i in range(4)
        ]
        candidate = [
            {"task_id": f"t{i}", "passed": True, "score": 0.8}
            for i in range(4)
        ]
        report = compare_paired_results(baseline, candidate)
        self.assertEqual(report["decision"], "eligible_for_holdout")
        self.assertAlmostEqual(report["score_delta"], 0.2)

    def test_pass_rate_regression_rejects_candidate(self):
        baseline = [
            {"task_id": f"t{i}", "passed": True, "score": 0.7}
            for i in range(4)
        ]
        candidate = [
            {"task_id": f"t{i}", "passed": i != 0, "score": 0.9}
            for i in range(4)
        ]
        report = compare_paired_results(baseline, candidate)
        self.assertEqual(report["decision"], "reject_or_revise")

    def test_mismatched_or_duplicate_tasks_are_rejected(self):
        with self.assertRaises(ValueError):
            compare_paired_results(
                [{"task_id": "a", "passed": True, "score": 1.0}],
                [{"task_id": "b", "passed": True, "score": 1.0}],
            )
        with self.assertRaises(ValueError):
            compare_paired_results(
                [
                    {"task_id": "a", "passed": True, "score": 1.0},
                    {"task_id": "a", "passed": True, "score": 1.0},
                ],
                [{"task_id": "a", "passed": True, "score": 1.0}],
            )

    def test_holdout_is_separately_required(self):
        baseline = [
            {"task_id": f"t{i}", "passed": True, "score": 0.6}
            for i in range(4)
        ]
        improved = [
            {"task_id": f"t{i}", "passed": True, "score": 0.8}
            for i in range(4)
        ]
        unchanged = [
            {"task_id": f"t{i}", "passed": True, "score": 0.6}
            for i in range(4)
        ]
        report = compare_with_holdout(baseline, improved, unchanged, unchanged)
        self.assertEqual(report["decision"], "reject_or_revise")
        self.assertFalse(report["automatic_promotion"])


if __name__ == "__main__":
    unittest.main()
