import unittest
from simulate_crossed_power import (
    calibrate_intercept,
    holm_directional_pass,
    power,
    two_way_contrast,
)


class CrossedPowerSimulationTests(unittest.TestCase):
    def test_intercept_calibration_is_finite(self):
        value = calibrate_intercept(0.70, 0.50, 0.35, 1000, 17)
        self.assertTrue(-12 < value < 12)

    def test_two_way_contrast_zero_for_identical_data(self):
        left = [("a", 1, 0), ("b", 2, 1), ("c", 1, 1), ("d", 2, 0)]
        right = [("e", 1, 0), ("f", 2, 1), ("g", 1, 1), ("h", 2, 0)]
        estimate, se = two_way_contrast(left, right)
        self.assertAlmostEqual(estimate, 0.0)
        self.assertGreaterEqual(se, 0.0)

    def test_holm_power_requires_positive_direction(self):
        self.assertEqual(
            holm_directional_pass(-0.40, 0.05, 0.30, 0.05, 2.4, 2.0),
            (False, True),
        )
        self.assertEqual(
            holm_directional_pass(-0.40, 0.05, -0.30, 0.05, 2.4, 2.0),
            (False, False),
        )

    def test_simulation_is_reproducible_and_labeled(self):
        first = power(n=20, p0=0.65, delta=0.10, participant_sd=0.3,
                      scenario_sd=0.2, reps=100, seed=91)
        second = power(n=20, p0=0.65, delta=0.10, participant_sd=0.3,
                       scenario_sd=0.2, reps=100, seed=91)
        self.assertEqual(first, second)
        self.assertEqual(first["status"], "simulation_sensitivity_not_confirmatory")
        self.assertIn("both_contrasts_pass_Holm", first["estimated_power"])

    def test_null_calibration_mode_is_available(self):
        result = power(n=20, p0=0.65, delta=0.0, participant_sd=0.3,
                       scenario_sd=0.2, reps=100, seed=92)
        self.assertEqual(result["mode"], "null_type1_error_diagnostic")
        self.assertEqual(result["status"], "simulation_sensitivity_not_confirmatory")
        self.assertGreaterEqual(result["estimated_power"]["both_contrasts_pass_Holm"], 0.0)

    def test_rejects_invalid_sample_or_repetitions(self):
        with self.assertRaises(ValueError):
            power(n=10, reps=100)
        with self.assertRaises(ValueError):
            power(n=20, reps=50)


if __name__ == "__main__":
    unittest.main()
