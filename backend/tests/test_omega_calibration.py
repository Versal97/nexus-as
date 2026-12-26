import unittest
from pydantic import ValidationError

from backend.app.omega_calibration import (
    CalibrationBatchIn, CalibrationObservation, evaluate_calibration,
)


class OmegaCalibrationTests(unittest.TestCase):
    def test_perfect_predictions_have_zero_brier_and_log_loss(self):
        rows = [
            {"probability": 1.0, "outcome": True},
            {"probability": 0.0, "outcome": False},
        ] * 5
        result = evaluate_calibration(CalibrationBatchIn(observations=rows))
        self.assertEqual(result["brier_score"], 0.0)
        self.assertEqual(result["log_loss"], 0.0)
        self.assertEqual(result["provider_calls"], 0)

    def test_calibration_bins_cover_zero_and_one_without_boundary_loss(self):
        rows = [
            {"probability": 0.0, "outcome": False},
            {"probability": 1.0, "outcome": True},
        ] * 5
        result = evaluate_calibration(CalibrationBatchIn(
            observations=rows, bin_count=2
        ))
        self.assertEqual([item["count"] for item in result["bins"]], [5, 5])
        self.assertEqual(result["expected_calibration_error"], 0.0)
        self.assertEqual(result["bins"][0]["mean_confidence"], 0.0)
        self.assertEqual(result["bins"][1]["mean_confidence"], 1.0)

    def test_calibration_error_reflects_miscalibrated_groups(self):
        rows = [
            {"probability": 0.8, "outcome": True},
            {"probability": 0.2, "outcome": False},
        ] * 5
        result = evaluate_calibration(CalibrationBatchIn(
            observations=rows, bin_count=2
        ))
        self.assertEqual(result["expected_calibration_error"], 0.2)

    def test_base_rate_forecast_has_zero_skill(self):
        rows = [
            {"probability": 0.5, "outcome": True},
            {"probability": 0.5, "outcome": False},
        ] * 5
        result = evaluate_calibration(CalibrationBatchIn(observations=rows))
        self.assertEqual(result["brier_skill_score_vs_base_rate"], 0.0)

    def test_overconfident_wrong_forecasts_are_penalized(self):
        rows = [
            {"probability": 0.99, "outcome": False},
            {"probability": 0.01, "outcome": True},
        ] * 5
        result = evaluate_calibration(CalibrationBatchIn(observations=rows))
        self.assertGreater(result["brier_score"], 0.9)
        self.assertGreater(result["log_loss"], 4.0)

    def test_report_has_reproducible_evidence_fingerprint(self):
        rows = [
            {"probability": 0.8, "outcome": True},
            {"probability": 0.2, "outcome": False},
        ] * 5
        first = evaluate_calibration(CalibrationBatchIn(
            system_id="versal-test", batch_id="batch-1", observations=rows
        ))
        second = evaluate_calibration(CalibrationBatchIn(
            system_id="versal-test", batch_id="batch-1", observations=rows
        ))
        self.assertEqual(first["evidence_fingerprint"], second["evidence_fingerprint"])
        self.assertEqual(len(first["evidence_fingerprint"]), 64)

    def test_constant_outcomes_report_undefined_base_rate_skill(self):
        rows = [{"probability": 0.7, "outcome": True}] * 10
        result = evaluate_calibration(CalibrationBatchIn(observations=rows))
        self.assertEqual(result["base_rate_brier_score"], 0.0)
        self.assertIsNone(result["brier_skill_score_vs_base_rate"])

    def test_blank_system_or_batch_identifier_is_rejected(self):
        rows = [{"probability": 0.5, "outcome": True}] * 10
        with self.assertRaises(ValidationError):
            CalibrationBatchIn(system_id="   ", observations=rows)
        with self.assertRaises(ValidationError):
            CalibrationBatchIn(batch_id="   ", observations=rows)

    def test_fingerprint_changes_when_system_identity_changes(self):
        rows = [
            {"probability": 0.8, "outcome": True},
            {"probability": 0.2, "outcome": False},
        ] * 5
        first = evaluate_calibration(CalibrationBatchIn(
            system_id="system-a", observations=rows
        ))
        second = evaluate_calibration(CalibrationBatchIn(
            system_id="system-b", observations=rows
        ))
        self.assertNotEqual(first["evidence_fingerprint"], second["evidence_fingerprint"])

    def test_invalid_probability_is_rejected(self):
        with self.assertRaises(ValidationError):
            CalibrationObservation(probability=1.1, outcome=True)

    def test_small_sample_is_rejected(self):
        with self.assertRaises(ValidationError):
            CalibrationBatchIn(observations=[
                {"probability": 0.5, "outcome": False}
            ] * 9)

    def test_bin_reports_wilson_interval_for_observed_frequency(self):
        rows = [{"probability": 0.5, "outcome": True}] * 10
        result = evaluate_calibration(CalibrationBatchIn(
            observations=rows, bin_count=2
        ))
        populated = result["bins"][1]
        interval = populated["observed_frequency_wilson_95"]
        self.assertLessEqual(interval["low"], 1.0)
        self.assertEqual(interval["high"], 1.0)
        self.assertLess(interval["low"], populated["observed_frequency"])

    def test_wilson_interval_narrows_with_more_observations(self):
        small = [{"probability": 0.5, "outcome": True}] * 10
        large = [{"probability": 0.5, "outcome": True}] * 100
        small_result = evaluate_calibration(CalibrationBatchIn(
            observations=small, bin_count=2
        ))
        large_result = evaluate_calibration(CalibrationBatchIn(
            observations=large, bin_count=2
        ))
        small_interval = small_result["bins"][1]["observed_frequency_wilson_95"]
        large_interval = large_result["bins"][1]["observed_frequency_wilson_95"]
        small_width = small_interval["high"] - small_interval["low"]
        large_width = large_interval["high"] - large_interval["low"]
        self.assertLess(large_width, small_width)

    def test_empty_bin_has_no_sampling_interval(self):
        rows = [{"probability": 0.1, "outcome": False}] * 10
        result = evaluate_calibration(CalibrationBatchIn(
            observations=rows, bin_count=2
        ))
        self.assertEqual(result["bins"][1]["count"], 0)
        self.assertIsNone(result["bins"][1]["observed_frequency_wilson_95"])

