#!/usr/bin/env python3
import unittest
from validate_adjudication import EXPECTED_IDS, validate_rows

def valid_rows():
    rows = []
    for sid in sorted(EXPECTED_IDS):
        rows.append({
            "scenario_id": sid,
            "expert1_label": "positive", "expert1_category": "API1:2023",
            "expert2_label": "positive", "expert2_category": "API1:2023",
            "expert3_label": "negative", "expert3_category": "NONE",
            "adjudicated_label": "positive", "adjudicated_category": "API1:2023",
            "adjudication_note": "Two of three reviewers identified an object authorization risk.",
        })
    return rows

class AdjudicationValidationTests(unittest.TestCase):
    def test_accepts_complete_consistent_key(self):
        self.assertEqual(validate_rows(valid_rows())["status"], "STRUCTURE_VALID")

    def test_rejects_missing_expert_vote(self):
        rows = valid_rows()
        rows[0]["expert2_label"] = ""
        with self.assertRaisesRegex(ValueError, "expert 2 label"):
            validate_rows(rows)

    def test_rejects_adjudication_against_majority(self):
        rows = valid_rows()
        rows[0]["adjudicated_label"] = "negative"
        rows[0]["adjudicated_category"] = "NONE"
        with self.assertRaisesRegex(ValueError, "2-of-3 majority"):
            validate_rows(rows)

    def test_rejects_invalid_category_and_missing_note(self):
        rows = valid_rows()
        rows[0]["adjudicated_category"] = "API99:2023"
        with self.assertRaisesRegex(ValueError, "valid expert-proposed"):
            validate_rows(rows)
        rows = valid_rows()
        rows[0]["adjudication_note"] = ""
        with self.assertRaisesRegex(ValueError, "note is required"):
            validate_rows(rows)

    def test_rejects_duplicate_or_missing_scenario(self):
        rows = valid_rows()
        rows[1]["scenario_id"] = rows[0]["scenario_id"]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_rows(rows)

if __name__ == "__main__":
    unittest.main()
