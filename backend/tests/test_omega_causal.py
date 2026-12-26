import unittest
from pydantic import ValidationError

from backend.app.omega_causal import CausalExperimentIn, evaluate_causal_design


class OmegaCausalTests(unittest.TestCase):
    def _case(self, **overrides):
        data = {
            "hypothesis": "Рандомизированное вмешательство улучшает результат теста.",
            "outcome_name": "test_accuracy",
            "sample_size": 120,
            "independent_replications": 3,
            "randomized_assignment": True,
            "control_group_present": True,
            "preregistered": True,
            "confounders_addressed": True,
            "blinded_evaluation": True,
            "effect_estimate": 0.12,
            "confidence_interval_low": 0.04,
            "confidence_interval_high": 0.20,
            "confidence_level": 0.95,
        }
        data.update(overrides)
        return CausalExperimentIn(**data)

    def test_reports_consistency_not_causality(self):
        result = evaluate_causal_design(self._case())
        self.assertEqual(result["status"], "evidence_consistent_with_nonzero_effect")
        self.assertFalse(result["causal_claim_permitted"])
        self.assertEqual(result["provider_calls"], 0)

    def test_missing_randomization_or_replication_blocks_design(self):
        result = evaluate_causal_design(self._case(
            randomized_assignment=False, independent_replications=1,
        ))
        self.assertEqual(result["status"], "design_not_ready")
        self.assertIn("randomized_assignment", result["missing_requirements"])
        self.assertIn("at_least_two_independent_replications", result["missing_requirements"])

    def test_interval_crossing_zero_is_inconclusive(self):
        result = evaluate_causal_design(self._case(
            confidence_interval_low=-0.03, confidence_interval_high=0.20,
        ))
        self.assertEqual(result["status"], "inconclusive_interval_includes_zero")
        self.assertFalse(result["causal_claim_permitted"])

    def test_inconsistent_interval_is_rejected(self):
        with self.assertRaises(ValidationError):
            self._case(effect_estimate=0.3)

    def test_non_finite_statistics_are_rejected(self):
        with self.assertRaises(ValidationError):
            self._case(effect_estimate=float("nan"))


    def test_missing_blinded_evaluation_blocks_minimum_design_gate(self):
        result = evaluate_causal_design(self._case(blinded_evaluation=False))
        self.assertEqual(result["status"], "design_not_ready")
        self.assertIn("blinded_evaluation", result["missing_requirements"])
        self.assertFalse(result["causal_claim_permitted"])
