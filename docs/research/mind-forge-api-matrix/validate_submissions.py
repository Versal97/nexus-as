#!/usr/bin/env python3
"""Strict structural validation for MF-API-MATRIX-EXP-001 submissions."""
import argparse
import csv
import math
import sys

REQUIRED = {"participant_id", "group", "scenario_id", "predicted_label",
            "predicted_risk_id", "confidence", "time_seconds"}

def validate_row(row, line):
    pid = (row.get("participant_id") or "").strip()
    sid = (row.get("scenario_id") or "").strip()
    group = (row.get("group") or "").strip()
    label = (row.get("predicted_label") or "").strip().lower()
    risk = (row.get("predicted_risk_id") or "").strip().upper()
    if not pid or not sid:
        raise ValueError(f"line {line}: participant_id and scenario_id are required")
    if group not in ("A", "B", "C"):
        raise ValueError(f"line {line}: invalid group {group!r}")
    if label not in ("positive", "negative"):
        raise ValueError(f"line {line}: invalid predicted_label {label!r}")
    if not risk:
        raise ValueError(f"line {line}: predicted_risk_id is required")
    if label == "positive" and risk == "NONE":
        raise ValueError(f"line {line}: positive prediction requires a risk category")
    if label == "negative" and risk != "NONE":
        raise ValueError(f"line {line}: negative prediction must use NONE category")
    raw_conf = (row.get("confidence") or "").strip()
    try:
        confidence = int(raw_conf)
    except ValueError:
        raise ValueError(f"line {line}: confidence must be an integer from 1 to 5")
    if str(confidence) != raw_conf or not 1 <= confidence <= 5:
        raise ValueError(f"line {line}: confidence must be an integer from 1 to 5")
    raw_time = (row.get("time_seconds") or "").strip()
    if raw_time:
        try:
            elapsed = float(raw_time)
        except ValueError:
            raise ValueError(f"line {line}: time_seconds must be numeric")
        if not math.isfinite(elapsed) or elapsed <= 0:
            raise ValueError(f"line {line}: time_seconds must be finite and positive")

def validate_file(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not REQUIRED.issubset(reader.fieldnames):
            raise ValueError("CSV header is missing required columns")
        rows = list(reader)
    if not rows:
        raise ValueError("submission file contains no records")
    seen = set()
    participant_groups = {}
    counts = {"A": 0, "B": 0, "C": 0}
    for line, row in enumerate(rows, start=2):
        validate_row(row, line)
        pid, sid, group = row["participant_id"].strip(), row["scenario_id"].strip(), row["group"].strip()
        if (pid, sid) in seen:
            raise ValueError(f"line {line}: duplicate participant/scenario pair {pid}/{sid}")
        seen.add((pid, sid))
        if pid in participant_groups and participant_groups[pid] != group:
            raise ValueError(f"line {line}: participant {pid} appears in multiple groups")
        participant_groups[pid] = group
        counts[group] += 1
    print({"status": "STRUCTURE_VALID", "rows": len(rows),
           "participants": len(participant_groups), "group_rows": counts})
    return 0

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submissions_csv")
    args = parser.parse_args()
    try:
        return validate_file(args.submissions_csv)
    except (OSError, ValueError) as exc:
        print(f"VALIDATION_FAILED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
