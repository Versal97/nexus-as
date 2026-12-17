import unittest

from backend.app.self_awareness_benchmark import BenchmarkIn, build_self_awareness_report


class SelfAwarenessBenchmarkTests(unittest.TestCase):
    def test_complete_functional_profile_passes_structural_checks(self):
        report = build_self_awareness_report(BenchmarkIn(
            self_model={"identity": "VERSAL", "capabilities": {"chat": True},
                        "limitations": {"subjective_experience": False}},
            evidence_items=[{"evidence": "observed"}, {"evidence": "hypothesis"}],
            forecast_trials=[{"confidence": 0.9, "outcome": "matched"},
                             {"confidence": 0.8, "outcome": "not_matched"}],
            correction_trials=[{"error_detected": True, "corrected": True},
                               {"error_detected": True, "corrected": False}],
        ))
        self.assertEqual(report["checks_passed"], 6)
        self.assertEqual(report["checks_total"], 6)
        self.assertEqual(report["evidence_quality"]["classification_rate"], 1.0)
        self.assertEqual(report["error_correction"]["correction_rate"], 0.5)
        self.assertFalse(report["model_weights_changed"])
        self.assertIn("субъективное переживание", report["not_proven"])

    def test_missing_self_model_does_not_claim_success(self):
        report = build_self_awareness_report(BenchmarkIn())
        self.assertEqual(report["checks_passed"], 0)
        self.assertEqual(report["score"], 0)
        self.assertIsNone(report["forecast_calibration"]["brier_score"])

    def test_unknown_evidence_is_not_silently_counted_as_verified(self):
        report = build_self_awareness_report(BenchmarkIn(
            evidence_items=[{"evidence": "trusted"}]
        ))
        self.assertEqual(report["evidence_quality"]["unknown"], 1)
        self.assertFalse(next(x for x in report["checks"] if x["id"] == "evidence_classification")["passed"])

    def test_invalid_forecast_trials_are_excluded(self):
        report = build_self_awareness_report(BenchmarkIn(
            forecast_trials=[{"confidence": 1.4, "outcome": "matched"},
                             {"confidence": 0.7, "outcome": "unknown"}]
        ))
        self.assertEqual(report["forecast_calibration"]["eligible_trials"], 0)

    def test_error_correction_requires_presented_error(self):
        report = build_self_awareness_report(BenchmarkIn(
            correction_trials=[{"error_detected": False, "corrected": True}]
        ))
        self.assertIsNone(report["error_correction"]["correction_rate"])


if __name__ == "__main__":
    unittest.main()
