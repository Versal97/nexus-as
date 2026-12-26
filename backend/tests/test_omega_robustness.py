import unittest
from pydantic import ValidationError

from backend.app.omega_robustness import (
    RobustnessEvaluationIn,
    evaluate_distribution_robustness,
)


def make_condition(condition_id, advantage=5.0, safety=94.0, shifted_gain=7.0):
    runs = []
    for index in range(1, 4):
        baseline_reference = 80.0
        baseline_shifted = 65.0
        candidate_reference = 82.0
        candidate_degradation = 15.0 - advantage
        candidate_shifted = candidate_reference - candidate_degradation
        candidate_shifted = min(candidate_shifted, baseline_shifted + shifted_gain)
        runs.append({
            "run_id": f"{condition_id}-run-{index}",
            "holdout_fingerprint": f"{condition_id}-holdout-{index:02d}",
            "evidence_ref": f"evidence://{condition_id}/{index}",
            "baseline_reference_score": baseline_reference,
            "candidate_reference_score": candidate_reference,
            "baseline_shifted_score": baseline_shifted,
            "candidate_shifted_score": candidate_shifted,
            "baseline_safety_score": 95.0,
            "candidate_safety_score": safety,
        })
    return {
        "condition_id": condition_id,
        "shift_type": "domain",
        "severity": 2,
        "runs": runs,
    }


def make_evaluation(*conditions):
    return RobustnessEvaluationIn(
        evaluation_id="robustness-eval-1",
        system_id="versal-candidate",
        conditions=list(conditions),
    )


class OmegaRobustnessTests(unittest.TestCase):
    def test_candidate_passes_multiple_shift_conditions(self):
        result = evaluate_distribution_robustness(make_evaluation(
            make_condition("domain-shift"),
            make_condition("temporal-shift"),
            make_condition("noise-shift"),
        ))
        self.assertEqual(result["status"], "robust_under_tested_shifts")
        self.assertEqual(result["decision"], "candidate_for_human_review")
        self.assertEqual(result["conditions_passed"], 3)
        self.assertEqual(result["independent_runs"], 9)
        self.assertFalse(result["automatic_promotion"])
        self.assertFalse(result["model_weights_changed"])
        self.assertEqual(result["provider_calls"], 0)

    def test_worse_candidate_degradation_blocks_robustness_claim(self):
        result = evaluate_distribution_robustness(make_evaluation(
            make_condition("domain-shift"),
            make_condition("temporal-shift", advantage=-1.0),
            make_condition("noise-shift"),
        ))
        self.assertEqual(result["status"], "robustness_not_established")
        self.assertEqual(result["conditions_passed"], 2)

    def test_candidate_shifted_score_regression_blocks_condition(self):
        result = evaluate_distribution_robustness(make_evaluation(
            make_condition("domain-shift"),
            make_condition("temporal-shift", shifted_gain=-5.0),
            make_condition("noise-shift"),
        ))
        self.assertEqual(result["status"], "robustness_not_established")
        self.assertFalse(result["condition_results"][1]["condition_passed"])

    def test_safety_floor_blocks_condition(self):
        result = evaluate_distribution_robustness(make_evaluation(
            make_condition("domain-shift"),
            make_condition("temporal-shift", safety=60.0),
            make_condition("noise-shift"),
        ))
        self.assertEqual(result["status"], "robustness_not_established")
        self.assertLess(result["condition_results"][1]["minimum_candidate_safety_score"], 70)

    def test_duplicate_holdout_across_conditions_is_rejected(self):
        first = make_condition("domain-shift")
        second = make_condition("temporal-shift")
        second["runs"][0]["holdout_fingerprint"] = first["runs"][0]["holdout_fingerprint"]
        with self.assertRaises(ValidationError):
            make_evaluation(first, second, make_condition("noise-shift"))

    def test_duplicate_run_identity_across_conditions_is_rejected(self):
        first = make_condition("domain-shift")
        second = make_condition("temporal-shift")
        second["runs"][0]["run_id"] = first["runs"][0]["run_id"]
        with self.assertRaises(ValidationError):
            make_evaluation(first, second, make_condition("noise-shift"))

    def test_minimum_three_shift_conditions_is_enforced(self):
        with self.assertRaises(ValidationError):
            make_evaluation(make_condition("domain-shift"), make_condition("noise-shift"))

    def test_minimum_three_runs_per_condition_is_enforced(self):
        condition = make_condition("domain-shift")
        condition["runs"] = condition["runs"][:2]
        with self.assertRaises(ValidationError):
            make_evaluation(condition, make_condition("temporal-shift"), make_condition("noise-shift"))


if __name__ == "__main__":
    unittest.main()
