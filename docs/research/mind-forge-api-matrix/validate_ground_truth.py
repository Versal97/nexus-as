#!/usr/bin/env python3
"""Strict completeness/consistency gate for the private adjudicated ground-truth CSV.

This validator does not create labels, judge their factual correctness, or replace
independent expert review. Keep populated keys and reviewer identities private.
"""
import argparse
import csv
import json
from pathlib import Path

FIELDS = [
    "scenario_id",
    "expert1_label", "expert1_category",
    "expert2_label", "expert2_category",
    "expert3_label", "expert3_category",
    "adjudicated_label", "adjudicated_category", "adjudication_note",
]
LABELS = {"positive", "negative"}


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"Unexpected ground-truth columns: {reader.fieldnames!r}; expected {FIELDS!r}")
        return list(reader)


def validate_ground_truth(rows, scenario_ids):
    expected = set(scenario_ids)
    if len(expected) != 60:
        raise ValueError(f"Scenario source must contain 60 unique IDs; got {len(expected)}")
    if len(rows) != 60:
        raise ValueError(f"Expected exactly 60 ground-truth rows; got {len(rows)}")

    seen = set()
    for line, row in enumerate(rows, start=2):
        sid = (row.get("scenario_id") or "").strip()
        if not sid:
            raise ValueError(f"Line {line}: empty scenario_id")
        if sid in seen:
            raise ValueError(f"Line {line}: duplicate scenario_id {sid}")
        if sid not in expected:
            raise ValueError(f"Line {line}: unknown scenario_id {sid}")
        seen.add(sid)

        reviewer_values = []
        for reviewer in ("expert1", "expert2", "expert3"):
            label = (row.get(f"{reviewer}_label") or "").strip().lower()
            category = (row.get(f"{reviewer}_category") or "").strip()
            if label not in LABELS:
                raise ValueError(f"{sid}: missing/invalid {reviewer}_label")
            if not category:
                raise ValueError(f"{sid}: missing {reviewer}_category")
            if (label == "negative") != (category.upper() == "NONE"):
                raise ValueError(f"{sid}: {reviewer} label/category mismatch")
            reviewer_values.append((label, category))

        adjudicated = (row.get("adjudicated_label") or "").strip().lower()
        category = (row.get("adjudicated_category") or "").strip()
        note = (row.get("adjudication_note") or "").strip()
        if adjudicated not in LABELS:
            raise ValueError(f"{sid}: missing/invalid adjudicated_label")
        if not category:
            raise ValueError(f"{sid}: missing adjudicated_category")
        if (adjudicated == "negative") != (category.upper() == "NONE"):
            raise ValueError(f"{sid}: adjudicated label/category mismatch")
        if not note:
            raise ValueError(f"{sid}: adjudication_note is required")
        if len(set(reviewer_values)) > 1 and len(note) < 12:
            raise ValueError(f"{sid}: reviewer disagreement requires a substantive adjudication_note")

    missing = sorted(expected - seen)
    if missing:
        raise ValueError(f"Missing scenario IDs: {missing}")
    return {"rows": len(rows), "scenarios": len(seen), "reviewer_columns_checked": 6,
            "adjudication_rows_checked": len(rows),
            "scope": "completeness_and_internal_consistency_only_not_factual_validation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ground_truth_csv", help="Private completed ground-truth CSV")
    parser.add_argument("--scenarios", default="docs/research/mind-forge-api-matrix/scenarios_blinded.json")
    args = parser.parse_args()
    with open(args.scenarios, encoding="utf-8") as handle:
        scenarios = json.load(handle)
    scenario_ids = [item["scenario_id"] for item in scenarios]
    result = validate_ground_truth(read_csv(args.ground_truth_csv), scenario_ids)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
