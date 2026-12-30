import unittest

from analyze_stability import analyze_stability


class StabilitySensitivityTests(unittest.TestCase):
    def make_data(self):
        key = {f"S{i:02d}": ("positive" if i % 2 else "negative") for i in range(1, 5)}
        rows = []
        for group in "ABC":
            for person in range(1, 3):
                pid = f"{group}{person}"
                for sid, gold in key.items():
                    prediction = gold
                    if group == "A" and person == 1 and sid == "S01":
                        prediction = "negative"
                    if group == "B" and person == 2 and sid == "S02":
                        prediction = "positive"
                    rows.append({
                        "group": group, "participant_id": pid, "scenario_id": sid,
                        "predicted_label": prediction, "time_seconds": "10",
                    })
        return rows, key

    def test_reports_both_leave_one_out_dimensions(self):
        rows, key = self.make_data()
        result = analyze_stability(rows, key)
        self.assertEqual(result["deletion_counts"]["scenarios"], 4)
        self.assertEqual(result["deletion_counts"]["participants"], 6)
        for contrast in result["contrasts"].values():
            self.assertEqual(contrast["leave_one_scenario_out"]["valid_deletions"], 4)
            self.assertEqual(contrast["leave_one_participant_out"]["valid_deletions"], 6)

    def test_rejects_duplicate_participant_scenario(self):
        rows, key = self.make_data()
        rows.append(dict(rows[0]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            analyze_stability(rows, key)

    def test_rejects_participant_in_multiple_groups(self):
        rows, key = self.make_data()
        extra = dict(rows[0])
        extra["group"] = "B"
        extra["scenario_id"] = "S05"
        key["S05"] = "positive"
        rows.append(extra)
        with self.assertRaisesRegex(ValueError, "multiple groups"):
            analyze_stability(rows, key)


if __name__ == "__main__":
    unittest.main()
