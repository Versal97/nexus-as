#!/usr/bin/env python3
"""Unit tests for strict submission integrity validation."""
import csv
import tempfile
import unittest
from pathlib import Path
from validate_submissions import validate_row, validate_file

class SubmissionIntegrityTests(unittest.TestCase):
    def row(self, **updates):
        row = {"participant_id": "P1", "group": "A", "scenario_id": "S1",
               "predicted_label": "positive", "predicted_risk_id": "API1:2023",
               "confidence": "4", "time_seconds": "12.5"}
        row.update(updates)
        return row

    def test_accepts_valid_positive_and_negative(self):
        validate_row(self.row(), 2)
        validate_row(self.row(predicted_label="negative", predicted_risk_id="NONE",
                              time_seconds=""), 3)

    def test_rejects_label_category_mismatch(self):
        with self.assertRaisesRegex(ValueError, "requires a risk category"):
            validate_row(self.row(predicted_risk_id="NONE"), 2)
        with self.assertRaisesRegex(ValueError, "must use NONE"):
            validate_row(self.row(predicted_label="negative"), 2)

    def test_rejects_bad_confidence_and_nonfinite_time(self):
        with self.assertRaisesRegex(ValueError, "confidence"):
            validate_row(self.row(confidence="6"), 2)
        with self.assertRaisesRegex(ValueError, "finite and positive"):
            validate_row(self.row(time_seconds="nan"), 2)

    def test_rejects_duplicate_participant_scenario(self):
        fields = ["participant_id", "group", "scenario_id", "predicted_label",
                  "predicted_risk_id", "confidence", "time_seconds"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "submissions.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerow(self.row())
                writer.writerow(self.row())
            with self.assertRaisesRegex(ValueError, "duplicate"):
                validate_file(path)

if __name__ == "__main__":
    unittest.main()
