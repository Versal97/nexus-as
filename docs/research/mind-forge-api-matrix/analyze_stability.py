#!/usr/bin/env python3
"""Leave-one-participant-out and leave-one-scenario-out sensitivity audit.

This is a deterministic diagnostic of influence, not a significance test,
causal analysis, or replacement for a prespecified crossed-effects model.
"""
import argparse
import csv
import json
from collections import defaultdict

from analyze_crossed_bootstrap import load_key, metrics
from validate_submissions import validate_file
from validate_ground_truth import read_csv as read_ground_truth, validate_ground_truth


def read_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def contrast(group_metrics):
    a, b, c = (group_metrics[g] for g in "ABC")
    def diff(x, y):
        return x - y if x is not None and y is not None else None
    return {
        "recall_C_minus_A": diff(c["recall"], a["recall"]),
        "recall_C_minus_B": diff(c["recall"], b["recall"]),
        "precision_C_minus_A": diff(c["precision"], a["precision"]),
    }


def summarize_influence(full, estimates):
    valid = [x for x in estimates if x is not None]
    if full is None or not valid:
        return {"full_estimate": full, "valid_deletions": len(valid),
                "min": None, "max": None, "max_absolute_shift": None,
                "same_direction_fraction": None}
    same = sum(1 for x in valid if (x == 0 and full == 0) or (x * full > 0))
    return {
        "full_estimate": full,
        "valid_deletions": len(valid),
        "min": min(valid),
        "max": max(valid),
        "max_absolute_shift": max(abs(x - full) for x in valid),
        "same_direction_fraction": same / len(valid),
    }


def analyze_stability(rows, key):
    grouped = {g: [] for g in "ABC"}
    participant_groups = defaultdict(set)
    seen = set()
    for row in rows:
        group = row["group"].strip()
        pid = row["participant_id"].strip()
        sid = row["scenario_id"].strip()
        if group not in grouped or sid not in key:
            raise ValueError(f"Unknown group or scenario in {pid}/{sid}")
        if (pid, sid) in seen:
            raise ValueError(f"Duplicate participant/scenario row: {pid}/{sid}")
        seen.add((pid, sid))
        participant_groups[pid].add(group)
        grouped[group].append(row)
    if any(len(groups) != 1 for groups in participant_groups.values()):
        raise ValueError("Participant appears in multiple groups")
    if any(not grouped[g] for g in "ABC"):
        raise ValueError("All groups A, B and C must contain submissions")

    full_metrics = {g: metrics(grouped[g], key) for g in "ABC"}
    full_contrasts = contrast(full_metrics)

    scenario_estimates = {name: [] for name in full_contrasts}
    for sid in sorted(key):
        reduced = {g: [r for r in grouped[g] if r["scenario_id"] != sid] for g in "ABC"}
        if any(not reduced[g] for g in "ABC"):
            continue
        estimates = contrast({g: metrics(reduced[g], key) for g in "ABC"})
        for name, value in estimates.items():
            scenario_estimates[name].append(value)

    participant_estimates = {name: [] for name in full_contrasts}
    for group in "ABC":
        pids = sorted({r["participant_id"] for r in grouped[group]})
        for pid in pids:
            reduced = {g: ([r for r in grouped[g] if r["participant_id"] != pid]
                           if g == group else grouped[g]) for g in "ABC"}
            if any(not reduced[g] for g in "ABC"):
                continue
            estimates = contrast({g: metrics(reduced[g], key) for g in "ABC"})
            for name, value in estimates.items():
                participant_estimates[name].append(value)

    return {
        "status": "deterministic_leave_one_out_sensitivity_not_confirmatory",
        "full_sample_metrics": full_metrics,
        "contrasts": {
            name: {
                "leave_one_scenario_out": summarize_influence(value, scenario_estimates[name]),
                "leave_one_participant_out": summarize_influence(value, participant_estimates[name]),
            }
            for name, value in full_contrasts.items()
        },
        "deletion_counts": {
            "scenarios": len(key),
            "participants": len(participant_groups),
            "participant_deletions": sum(len({r["participant_id"] for r in grouped[g]}) for g in "ABC"),
        },
        "limitations": [
            "Leave-one-out ranges are influence diagnostics, not confidence intervals or p-values.",
            "They do not correct confounding, protocol violations, or errors in the adjudicated key.",
            "This deterministic check does not replace a prespecified crossed-effects model or independent statistical review.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submissions", required=True)
    parser.add_argument("--key", required=True, help="Private adjudicated CSV; never commit it")
    parser.add_argument("--out", default="stability-sensitivity-results.json")
    parser.add_argument("--scenarios", default="docs/research/mind-forge-api-matrix/scenarios_blinded.json")
    args = parser.parse_args()
    validate_file(args.submissions)
    ground_truth_rows = read_ground_truth(args.key)
    with open(args.scenarios, encoding="utf-8") as handle:
        scenario_ids = [item["scenario_id"] for item in json.load(handle)]
    validate_ground_truth(ground_truth_rows, scenario_ids)
    result = analyze_stability(read_rows(args.submissions), load_key(args.key))
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    print(json.dumps({"out": args.out, "status": result["status"],
                      "contrasts": list(result["contrasts"])}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
