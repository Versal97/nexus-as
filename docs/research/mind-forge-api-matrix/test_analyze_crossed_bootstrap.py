#!/usr/bin/env python3
"""Unit tests for the exploratory crossed participant-scenario bootstrap."""
import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("analyze_crossed_bootstrap.py")
SPEC = importlib.util.spec_from_file_location("crossed_bootstrap", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class CrossedBootstrapTests(unittest.TestCase):
    def write_csv(self, rows, fields):
        handle = tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8", suffix=".csv", delete=False)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
        handle.close()
        self.addCleanup(Path(handle.name).unlink, missing_ok=True)
        return handle.name

    def test_load_key_requires_60_unique_adjudicated_scenarios(self):
        rows = [
            {"scenario_id": f"S{i:02}", "adjudicated_label": "positive" if i % 2 else "negative",
             "adjudicated_category": "API1" if i % 2 else "NONE"}
            for i in range(60)
        ]
        path = self.write_csv(rows, ["scenario_id", "adjudicated_label", "adjudicated_category"])
        key = MODULE.load_key(path)
        self.assertEqual(len(key), 60)
        self.assertEqual(key["S01"], "positive")

    def test_load_key_rejects_unadjudicated_row(self):
        rows = [
            {"scenario_id": f"S{i:02}", "adjudicated_label": "" if i == 0 else "negative",
             "adjudicated_category": "NONE"}
            for i in range(60)
        ]
        path = self.write_csv(rows, ["scenario_id", "adjudicated_label", "adjudicated_category"])
        with self.assertRaisesRegex(ValueError, "Unadjudicated"):
            MODULE.load_key(path)

    def test_load_key_rejects_label_category_mismatch(self):
        rows = [
            {"scenario_id": f"S{i:02}", "adjudicated_label": "negative",
             "adjudicated_category": "API1" if i == 0 else "NONE"}
            for i in range(60)
        ]
        path = self.write_csv(rows, ["scenario_id", "adjudicated_label", "adjudicated_category"])
        with self.assertRaisesRegex(ValueError, "must use NONE"):
            MODULE.load_key(path)

    def test_metrics_rejects_nonfinite_or_invalid_time(self):
        key = {"S1": "positive"}
        for raw in ("nan", "inf", "-inf", "0", "not-a-number"):
            row = {"participant_id": "P1", "scenario_id": "S1",
                   "predicted_label": "positive", "time_seconds": raw}
            with self.subTest(time_seconds=raw):
                with self.assertRaises(ValueError):
                    MODULE.metrics([row], key)

    def test_metrics_and_two_way_weights(self):
        key = {"S1": "positive", "S2": "negative"}
        rows = [
            {"participant_id": "P1", "scenario_id": "S1", "predicted_label": "positive", "time_seconds": "10"},
            {"participant_id": "P1", "scenario_id": "S2", "predicted_label": "positive", "time_seconds": "20"},
            {"participant_id": "P2", "scenario_id": "S1", "predicted_label": "negative", "time_seconds": "30"},
            {"participant_id": "P2", "scenario_id": "S2", "predicted_label": "negative", "time_seconds": "40"},
        ]
        result = MODULE.metrics(rows, key, {"P1": 2, "P2": 0}, {"S1": 1, "S2": 1})
        self.assertEqual(result["tp"], 2)
        self.assertEqual(result["fp"], 2)
        self.assertEqual(result["fn"], 0)
        self.assertEqual(result["tn"], 0)
        self.assertEqual(result["recall"], 1.0)
        self.assertEqual(result["precision"], 0.5)

    def test_scenario_balance_accepts_expected_allocation(self):
        rows = [
            {"scenario_id": "S1"} for _ in range(3)
        ] + [
            {"scenario_id": "S2"} for _ in range(3)
        ]
        MODULE.validate_scenario_balance(rows, ["S1", "S2"], 3)

    def test_scenario_balance_rejects_missing_or_overrepresented_scenario(self):
        rows = [
            {"scenario_id": "S1"} for _ in range(4)
        ] + [
            {"scenario_id": "S2"} for _ in range(2)
        ]
        with self.assertRaisesRegex(ValueError, "unbalanced"):
            MODULE.validate_scenario_balance(rows, ["S1", "S2", "S3"], 3)

    def test_percentile_interpolates(self):
        self.assertAlmostEqual(MODULE.percentile([0, 10], 0.25), 2.5)


if __name__ == "__main__":
    unittest.main()
