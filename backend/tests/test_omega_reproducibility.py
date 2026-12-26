import unittest
from pydantic import ValidationError

from backend.app.omega_reproducibility import (
    ReproducibilityBatchIn,
    evaluate_reproducibility,
)


def make_run(index, gain=4.0, pass_delta=0.0):
    return {
        "run_id": f"run-{index}",
        "run_fingerprint": f"run-fingerprint-{index:02d}",
        "dataset_fingerprint": "dataset-v1",
        "holdout_fingerprint": f"holdout-{index:02d}",
        "evaluator_version": "rubric-v1",
        "evidence_ref": f"evidence://run-{index}",
        "baseline_score": 70.0,
        "candidate_score": 70.0 + gain,
        "baseline_pass_rate": 0.75,
        "candidate_pass_rate": 0.75 + pass_delta,
    }


class OmegaReproducibilityTests(unittest.TestCase):
    def test_three_independent_positive_runs_are_eligible_for_human_review(self):
        body = ReproducibilityBatchIn(
            hypothesis_id="hyp-1",
            dimension="reasoning",
            minimum_gain=2.0,
            runs=[make_run(1), make_run(2), make_run(3)],
        )
        result = evaluate_reproducibility(body)
        self.assertEqual(result["status"], "reproduced_across_independent_runs")
        self.assertEqual(result["decision"], "candidate_for_human_review")
        self.assertEqual(result["distinct_holdout_sets"], 3)
        self.assertFalse(result["automatic_approval"])
        self.assertFalse(result["model_weights_changed"])
        self.assertEqual(result["provider_calls"], 0)

    def test_insufficient_runs_never_pass(self):
        result = evaluate_reproducibility(ReproducibilityBatchIn(
            hypothesis_id="hyp-2",
            dimension="transfer",
            runs=[make_run(1), make_run(2)],
        ))
        self.assertEqual(result["status"], "insufficient_independent_runs")
        self.assertEqual(result["decision"], "not_eligible")

    def test_one_failed_replication_blocks_reproducibility(self):
        result = evaluate_reproducibility(ReproducibilityBatchIn(
            hypothesis_id="hyp-3",
            dimension="reasoning",
            runs=[make_run(1), make_run(2), make_run(3, gain=1.0)],
        ))
        self.assertEqual(result["status"], "not_reproduced")
        self.assertEqual(result["positive_gain_runs"], 2)

    def test_duplicate_holdout_fingerprint_is_rejected(self):
        first = make_run(1)
        second = make_run(2)
        second["holdout_fingerprint"] = first["holdout_fingerprint"]
        with self.assertRaises(ValidationError):
            ReproducibilityBatchIn(
                hypothesis_id="hyp-4",
                dimension="reasoning",
                runs=[first, second, make_run(3)],
            )

    def test_dataset_and_evaluator_must_match(self):
        second = make_run(2)
        second["dataset_fingerprint"] = "different-dataset"
        with self.assertRaises(ValidationError):
            ReproducibilityBatchIn(
                hypothesis_id="hyp-5",
                dimension="reasoning",
                runs=[make_run(1), second, make_run(3)],
            )


if __name__ == "__main__":
    unittest.main()
