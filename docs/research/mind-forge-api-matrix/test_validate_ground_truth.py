import unittest

from validate_ground_truth import FIELDS, validate_ground_truth


SCENARIOS = [f"S-{i:03d}" for i in range(1, 61)]


def valid_rows():
    rows = []
    for sid in SCENARIOS:
        row = {field: "" for field in FIELDS}
        row["scenario_id"] = sid
        for reviewer in ("expert1", "expert2", "expert3"):
            row[f"{reviewer}_label"] = "positive"
            row[f"{reviewer}_category"] = "API1"
        row["adjudicated_label"] = "positive"
        row["adjudicated_category"] = "API1"
        row["adjudication_note"] = "Согласованная оценка."
        rows.append(row)
    return rows


class GroundTruthValidationTests(unittest.TestCase):
    def test_accepts_complete_consistent_key(self):
        result = validate_ground_truth(valid_rows(), SCENARIOS)
        self.assertEqual(result["rows"], 60)

    def test_rejects_missing_or_duplicate_scenario(self):
        rows = valid_rows()
        rows[-1]["scenario_id"] = rows[0]["scenario_id"]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_ground_truth(rows, SCENARIOS)

    def test_rejects_unknown_scenario(self):
        rows = valid_rows()
        rows[0]["scenario_id"] = "S-999"
        with self.assertRaisesRegex(ValueError, "unknown"):
            validate_ground_truth(rows, SCENARIOS)

    def test_rejects_missing_reviewer_assessment(self):
        rows = valid_rows()
        rows[0]["expert2_label"] = ""
        with self.assertRaisesRegex(ValueError, "expert2_label"):
            validate_ground_truth(rows, SCENARIOS)

    def test_rejects_label_category_mismatch(self):
        rows = valid_rows()
        rows[0]["expert1_label"] = "negative"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            validate_ground_truth(rows, SCENARIOS)

    def test_requires_adjudication_note(self):
        rows = valid_rows()
        rows[0]["adjudication_note"] = ""
        with self.assertRaisesRegex(ValueError, "adjudication_note"):
            validate_ground_truth(rows, SCENARIOS)

    def test_requires_explanation_when_reviewers_disagree(self):
        rows = valid_rows()
        rows[0]["expert2_label"] = "negative"
        rows[0]["expert2_category"] = "NONE"
        rows[0]["adjudication_note"] = "ok"
        with self.assertRaisesRegex(ValueError, "substantive"):
            validate_ground_truth(rows, SCENARIOS)


if __name__ == "__main__":
    unittest.main()
