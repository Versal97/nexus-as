#!/usr/bin/env python3
"""Validate completeness and internal consistency of the private adjudication key.

This validates records only. It cannot establish expert competence or truth.
"""
import argparse
import csv
import sys
from collections import Counter

RISK_IDS = {f"API{i}:2023" for i in range(1, 11)}
LABELS = {"positive", "negative"}
FIELDS = ["scenario_id", "expert1_label", "expert1_category",
          "expert2_label", "expert2_category", "expert3_label",
          "expert3_category", "adjudicated_label", "adjudicated_category",
          "adjudication_note"]
EXPECTED_IDS = {f"S-{i:03d}" for i in range(1, 61)}

def validate_rows(rows):
    if len(rows) != 60:
        raise ValueError(f"Expected 60 adjudication rows; got {len(rows)}")
    seen = set()
    for line, row in enumerate(rows, start=2):
        sid = (row.get("scenario_id") or "").strip()
        if sid not in EXPECTED_IDS or sid in seen:
            raise ValueError(f"line {line}: missing, unknown or duplicate scenario_id {sid!r}")
        seen.add(sid)
        votes = []
        positive_categories = []
        for n in range(1, 4):
            label = (row.get(f"expert{n}_label") or "").strip().lower()
            category = (row.get(f"expert{n}_category") or "").strip().upper()
            if label not in LABELS:
                raise ValueError(f"line {line}: expert {n} label is missing or invalid")
            if label == "positive":
                if category not in RISK_IDS:
                    raise ValueError(f"line {line}: expert {n} positive category is invalid")
                positive_categories.append(category)
            elif category != "NONE":
                raise ValueError(f"line {line}: expert {n} negative category must be NONE")
            votes.append(label)
        adjudicated = (row.get("adjudicated_label") or "").strip().lower()
        category = (row.get("adjudicated_category") or "").strip().upper()
        note = (row.get("adjudication_note") or "").strip()
        if adjudicated not in LABELS:
            raise ValueError(f"line {line}: adjudicated label is missing or invalid")
        majority = Counter(votes).most_common(1)[0][0]
        if adjudicated != majority:
            raise ValueError(f"line {line}: adjudicated label disagrees with 2-of-3 majority")
        if adjudicated == "positive":
            if category not in RISK_IDS or category not in positive_categories:
                raise ValueError(f"line {line}: adjudicated category must be a valid expert-proposed risk")
        elif category != "NONE":
            raise ValueError(f"line {line}: negative adjudication category must be NONE")
        if not note:
            raise ValueError(f"line {line}: adjudication note is required")
    if seen != EXPECTED_IDS:
        raise ValueError("Adjudication key must contain each S-001..S-060 exactly once")
    return {"rows": len(rows), "status": "STRUCTURE_VALID"}

def validate_file(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"CSV columns must exactly match: {FIELDS}")
        rows = list(reader)
    return validate_rows(rows)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key_csv", help="Private adjudication CSV; do not commit publicly")
    args = parser.parse_args()
    try:
        print(validate_file(args.key_csv))
        return 0
    except (OSError, ValueError) as exc:
        print(f"VALIDATION_FAILED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
