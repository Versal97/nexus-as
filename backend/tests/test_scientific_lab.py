import unittest

from pydantic import ValidationError

from backend.app.scientific_lab import (
    SimulationIn,
    _error_metrics,
    _sensitivity,
    simulate,
)


class ScientificModelingTests(unittest.TestCase):
    def test_baseline_and_alternative_scenario(self):
        body = SimulationIn(
            variables={"price": 10, "units": 5, "cost": 20},
            outputs={"revenue": "price * units", "profit": "price * units - cost"},
            scenarios=[{"name": "price_up", "overrides": {"price": 12}}],
        )
        result = simulate(body)
        self.assertEqual(result["status"], "calculated")
        self.assertEqual(result["baseline"]["predictions"]["revenue"], 50)
        self.assertEqual(result["scenarios"][0]["predictions"]["profit"], 40)
        self.assertFalse(result["memory_write"])
        self.assertFalse(result["production_changed"])

    def test_sensitivity_is_deterministic(self):
        outputs = {"total": "a * b"}
        variables = {"a": 10.0, "b": 2.0}
        baseline = {"total": 20.0}
        first = _sensitivity(outputs, variables, baseline, 0.1)
        second = _sensitivity(outputs, variables, baseline, 0.1)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 2)

    def test_prediction_error_metrics(self):
        metrics = _error_metrics({"x": 110.0, "y": 18.0}, {"x": 100.0, "y": 20.0})
        self.assertEqual(metrics["compared_outputs"], 2)
        self.assertEqual(metrics["mae"], 6)
        self.assertAlmostEqual(metrics["rmse"], (104 ** 0.5))
        self.assertEqual(metrics["mape_percent"], 10)

    def test_zero_actual_is_excluded_from_mape(self):
        metrics = _error_metrics({"x": 5.0}, {"x": 0.0})
        self.assertIsNone(metrics["mape_percent"])
        self.assertEqual(metrics["zero_actuals_excluded_from_mape"], 1)

    def test_unknown_scenario_parameter_is_rejected(self):
        with self.assertRaises(ValidationError):
            SimulationIn(
                variables={"x": 1},
                outputs={"y": "x + 1"},
                scenarios=[{"name": "bad", "overrides": {"secret": 2}}],
            )

    def test_duplicate_scenario_names_are_rejected(self):
        with self.assertRaises(ValidationError):
            SimulationIn(
                variables={"x": 1},
                outputs={"y": "x + 1"},
                scenarios=[
                    {"name": "same", "overrides": {}},
                    {"name": "same", "overrides": {}},
                ],
            )

    def test_unsafe_formula_is_rejected_without_execution(self):
        body = SimulationIn(
            variables={"x": 1},
            outputs={"bad": "__import__('os')"},
        )
        result = simulate(body)
        self.assertEqual(result["status"], "model_rejected")
        self.assertFalse(result["code_execution"])

    def test_boolean_output_is_rejected(self):
        body = SimulationIn(
            variables={"x": 1},
            outputs={"bad": "x > 0"},
        )
        result = simulate(body)
        self.assertEqual(result["status"], "model_rejected")

    def test_invalid_actual_output_reference_is_rejected(self):
        with self.assertRaises(ValidationError):
            SimulationIn(
                variables={"x": 1},
                outputs={"y": "x + 1"},
                actuals={"unknown": 2},
            )


if __name__ == "__main__":
    unittest.main()
