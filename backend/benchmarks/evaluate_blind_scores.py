#!/usr/bin/env python3
"""Evaluate blinded A/B scores after a human evaluator has completed the CSV."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.model_benchmark import CaseScore, DIMENSION_WEIGHTS, compare_paired_systems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path, required=True, help="Completed score_template.csv")
    parser.add_argument("--key", type=Path, required=True, help="blind_key.json; do not share with evaluators")
    parser.add_argument("--output", type=Path, default=Path("benchmark-report.json"))
    args = parser.parse_args()

    key_data = json.loads(args.key.read_text(encoding="utf-8"))
    mapping = {item["case_id"]: item["labels"] for item in key_data["mapping"]}
    baseline_name = key_data.get("baseline", "Luna")
    candidate_name = key_data.get("candidate", "Astra")
    baseline, candidate = [], []
    seen = set()

    with args.scores.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"case_id"} | {
            f"{label}_{dimension}"
            for label in ("A", "B") for dimension in DIMENSION_WEIGHTS
        }
        missing = required - set(reader.fieldnames or [])
        if missing:
            parser.error(f"Score CSV is missing columns: {sorted(missing)}")
        for row in reader:
            case_id = (row.get("case_id") or "").strip()
            if not case_id:
                continue
            if case_id in seen:
                parser.error(f"Duplicate score row for {case_id}")
            seen.add(case_id)
            if case_id not in mapping:
                parser.error(f"No blind identity mapping for {case_id}")
            scored = {}
            for label in ("A", "B"):
                dimensions = {}
                for dimension in DIMENSION_WEIGHTS:
                    raw = (row.get(f"{label}_{dimension}") or "").strip()
                    if not raw:
                        parser.error(f"Missing score: {case_id} {label}_{dimension}")
                    try:
                        dimensions[dimension] = float(raw)
                    except ValueError:
                        parser.error(f"Invalid numeric score: {case_id} {label}_{dimension}")
                scored[label] = dimensions
            for label in ("A", "B"):
                system = mapping[case_id].get(label)
                if system not in (baseline_name, candidate_name):
                    parser.error(f"Unexpected system mapping for {case_id} label {label}: {system}")
                item = CaseScore(case_id, system, scored[label])
                item.weighted_score()
                (baseline if system == baseline_name else candidate).append(item)

    report = compare_paired_systems(baseline, candidate)
    report["benchmark_version"] = "luna_astra_v1"
    report["evaluation_protocol"] = "blinded human scoring; paired identical prompts"
    report["model_identifiers"] = key_data.get("models", {})
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Saved report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
