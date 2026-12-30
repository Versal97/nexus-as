import random
import unittest

from generate_assignment import build_assignment


class AssignmentGeneratorTests(unittest.TestCase):
    def key(self):
        return [
            {"scenario_id": f"S-{i:03d}",
             "adjudicated_label": "positive" if i <= 40 else "negative"}
            for i in range(1, 61)
        ]

    def test_builds_balanced_plan(self):
        plan = build_assignment(self.key(), random.Random(20261230))
        self.assertEqual(len(plan), 180)
        for group in "ABC":
            members = [row for row in plan if row["group"] == group]
            self.assertEqual(len(members), 60)
            exposure = {f"S-{i:03d}": 0 for i in range(1, 61)}
            for member in members:
                ids = member["scenario_ids"].split(";")
                self.assertEqual(len(ids), 30)
                self.assertEqual(len(set(ids)), 30)
                positives = sum(int(sid[-3:]) <= 40 for sid in ids)
                self.assertEqual(positives, 20)
                for sid in ids:
                    exposure[sid] += 1
            self.assertEqual(set(exposure.values()), {30})

    def test_rejects_wrong_class_counts(self):
        rows = self.key()
        rows[-1]["adjudicated_label"] = "positive"
        with self.assertRaisesRegex(ValueError, "Expected 40 positive"):
            build_assignment(rows, random.Random(1))


if __name__ == "__main__":
    unittest.main()
