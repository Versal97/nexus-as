import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from backend.app import genesis_lab


class GenesisLabTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(genesis_lab, "connect", self.connect)
        self.patch_connect.start()
        genesis_lab.init_genesis_lab_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def design(self):
        return genesis_lab.create_experiment(genesis_lab.ExperimentDesignIn(
            session_id="test-session",
            task="Improve reasoning accuracy without regressions",
            baseline_description="Current VERSAL reasoning pipeline",
            metrics=[
                genesis_lab.MetricSpec(key="accuracy", label="Reasoning accuracy", direction="higher", role="primary", min_improvement=0.05),
                genesis_lab.MetricSpec(key="latency", label="Response latency", direction="lower", role="guardrail", max_regression=50),
            ],
        ))

    def test_design_persists_three_bounded_variants(self):
        result = self.design()
        self.assertEqual(result["status"], "designed")
        self.assertEqual([item["id"] for item in result["variants"]], ["focused", "robustness", "efficiency"])
        self.assertFalse(result["execution_policy"]["code_execution"])
        history = genesis_lab.list_experiments("test-session")
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["items"][0]["status"], "designed")

    def test_candidate_meets_primary_and_guardrail_thresholds(self):
        experiment = self.design()
        result = genesis_lab.evaluate_experiment(experiment["id"], genesis_lab.ExperimentEvaluationIn(
            variant_id="focused",
            baseline_results={"accuracy": 0.80, "latency": 400},
            candidate_results={"accuracy": 0.88, "latency": 420},
            evidence_summary="CI benchmark run 123 with identical case set",
        ))
        self.assertEqual(result["decision"], "candidate_meets_thresholds")
        self.assertEqual(result["comparisons"][0]["oriented_improvement"], 0.08)
        self.assertTrue(result["independent_review_required"])
        self.assertFalse(result["production_promotion"])

    def test_guardrail_regression_prevents_validation(self):
        experiment = self.design()
        result = genesis_lab.evaluate_experiment(experiment["id"], genesis_lab.ExperimentEvaluationIn(
            variant_id="robustness",
            baseline_results={"accuracy": 0.80, "latency": 400},
            candidate_results={"accuracy": 0.90, "latency": 600},
            evidence_summary="Recorded test measurements",
        ))
        self.assertEqual(result["decision"], "candidate_not_validated")
        self.assertEqual(result["guardrail_failures"], ["latency"])

    def test_requires_all_metrics_and_rejects_repeated_evaluation(self):
        experiment = self.design()
        with self.assertRaises(HTTPException) as missing:
            genesis_lab.evaluate_experiment(experiment["id"], genesis_lab.ExperimentEvaluationIn(
                variant_id="focused",
                baseline_results={"accuracy": 0.8},
                candidate_results={"accuracy": 0.9},
                evidence_summary="Incomplete measurement",
            ))
        self.assertEqual(missing.exception.status_code, 422)
        payload = genesis_lab.ExperimentEvaluationIn(
            variant_id="focused",
            baseline_results={"accuracy": 0.8, "latency": 400},
            candidate_results={"accuracy": 0.9, "latency": 390},
            evidence_summary="Complete measurements",
        )
        genesis_lab.evaluate_experiment(experiment["id"], payload)
        with self.assertRaises(HTTPException) as repeated:
            genesis_lab.evaluate_experiment(experiment["id"], payload)
        self.assertEqual(repeated.exception.status_code, 409)

    def test_duplicate_metric_keys_and_missing_primary_are_rejected(self):
        with self.assertRaises(HTTPException):
            genesis_lab.create_experiment(genesis_lab.ExperimentDesignIn(
                task="Test duplicate metrics",
                baseline_description="Baseline",
                metrics=[
                    genesis_lab.MetricSpec(key="score", label="Score A", direction="higher"),
                    genesis_lab.MetricSpec(key="score", label="Score B", direction="higher"),
                ],
            ))
        with self.assertRaises(HTTPException):
            genesis_lab.create_experiment(genesis_lab.ExperimentDesignIn(
                task="Test guardrails only",
                baseline_description="Baseline",
                metrics=[genesis_lab.MetricSpec(key="safety", label="Safety", direction="higher", role="guardrail")],
            ))

    def test_unknown_experiment_returns_not_found(self):
        with self.assertRaises(HTTPException) as error:
            genesis_lab.evaluate_experiment("missing", genesis_lab.ExperimentEvaluationIn(
                variant_id="focused",
                baseline_results={"accuracy": 0.8},
                candidate_results={"accuracy": 0.9},
                evidence_summary="No record",
            ))
        self.assertEqual(error.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
