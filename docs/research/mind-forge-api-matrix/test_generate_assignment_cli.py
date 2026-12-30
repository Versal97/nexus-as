#!/usr/bin/env python3
"""End-to-end tests for private assignment generator CLI."""
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("generate_assignment.py")


class AssignmentCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.scenarios = self.root / "scenarios.json"
        self.key = self.root / "private-key.csv"
        self.output = self.root / "private-plan.csv"
        scenario_rows = [{"scenario_id": f"S-{i:03d}"} for i in range(1, 61)]
        self.scenarios.write_text(json.dumps(scenario_rows), encoding="utf-8")
        fields = [
            "scenario_id",
            "expert1_label", "expert1_category",
            "expert2_label", "expert2_category",
            "expert3_label", "expert3_category",
            "adjudicated_label", "adjudicated_category", "adjudication_note",
        ]
        with self.key.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for i in range(1, 61):
                label = "positive" if i <= 40 else "negative"
                category = "API1:2023" if label == "positive" else "NONE"
                row = {"scenario_id": f"S-{i:03d}", "adjudicated_label": label,
                       "adjudicated_category": category, "adjudication_note": "Test fixture only."}
                for reviewer in ("expert1", "expert2", "expert3"):
                    row[f"{reviewer}_label"] = label
                    row[f"{reviewer}_category"] = category
                writer.writerow(row)

    def run_cli(self):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--key", str(self.key),
             "--scenarios", str(self.scenarios), "--out", str(self.output)],
            cwd=self.root, capture_output=True, text=True, check=False,
        )

    def test_cli_writes_balanced_private_plan(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        with self.output.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 180)
        for group in "ABC":
            members = [row for row in rows if row["group"] == group]
            self.assertEqual(len(members), 60)
            exposure = {f"S-{i:03d}": 0 for i in range(1, 61)}
            for member in members:
                ids = member["scenario_ids"].split(";")
                self.assertEqual(len(ids), 30)
                self.assertEqual(len(set(ids)), 30)
                self.assertEqual(sum(int(sid[-3:]) <= 40 for sid in ids), 20)
                for sid in ids:
                    exposure[sid] += 1
            self.assertEqual(set(exposure.values()), {30})
        if os.name == "posix":
            self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)

    def test_cli_refuses_to_overwrite_existing_output(self):
        self.output.write_text("keep-existing\n", encoding="utf-8")
        result = self.run_cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "keep-existing\n")

    def test_cli_rejects_incomplete_key_without_creating_output(self):
        self.key.write_text("scenario_id,adjudicated_label\nS-001,positive\n", encoding="utf-8")
        result = self.run_cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
