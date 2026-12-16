import os
import tempfile
import unittest
from unittest.mock import patch

from backend.app import db as db_module
from backend.app.scientific_lab import init_scientific_lab_db, list_experiments, get_experiment, review_experiment, ExperimentReviewIn

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.scientific_lab import (
    SimulationIn,
    _error_metrics,
    _sensitivity,
    simulate,
)


class ScientificModelingTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.db_path_patch = patch.object(db_module, "DB_PATH", self.db_path)
        self.db_path_patch.start()
        init_scientific_lab_db()

    def tearDown(self):
        self.db_path_patch.stop()
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)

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
        self.assertIsInstance(result["experiment_id"], int)
        self.assertEqual(result["review_status"], "unreviewed")

    def test_experiment_history_is_persisted_and_session_scoped(self):
        body = SimulationIn(session_id="session-a", variables={"x": 2}, outputs={"y": "x * 3"})
        result = simulate(body)
        self.assertEqual(list_experiments("session-a", 30)["count"], 1)
        self.assertEqual(list_experiments("session-b", 30)["count"], 0)
        self.assertEqual(get_experiment(result["experiment_id"], "session-a")["result"]["baseline"]["predictions"]["y"], 6)
        with self.assertRaises(HTTPException) as context:
            get_experiment(result["experiment_id"], "session-b")
        self.assertEqual(context.exception.status_code, 404)

    def test_review_marks_user_decision_without_promoting_knowledge(self):
        result = simulate(SimulationIn(session_id="review-session", variables={"x": 2}, outputs={"y": "x + 1"}))
        reviewed = review_experiment(
            result["experiment_id"],
            ExperimentReviewIn(session_id="review-session", decision="validated_by_user", note="Проверено вручную"),
        )
        self.assertEqual(reviewed["review_status"], "validated_by_user")
        self.assertFalse(reviewed["scientific_proof"])
        self.assertFalse(reviewed["knowledge_promoted"])
        self.assertEqual(get_experiment(result["experiment_id"], "review-session")["review_note"], "Проверено вручную")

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
        self.assertAlmostEqual(metrics["rmse"], (52 ** 0.5))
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
