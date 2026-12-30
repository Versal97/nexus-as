#!/usr/bin/env python3
"""Two-way (participant × scenario) pigeonhole bootstrap for MF-API-MATRIX-EXP-001.

This is a sensitivity/interval estimator, not a substitute for a prespecified
GLMM or a statistician's review. It resamples participants within groups and
scenario IDs globally, then weights each observed row by the product of its
participant and scenario multiplicities. The same scenario resample is used
for all groups so contrasts remain comparable.
"""
import argparse
import csv
import json
import random
import math
from collections import Counter, defaultdict


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def percentile(values, p):
    values = sorted(values)
    if not values:
        return None
    pos = (len(values) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def load_key(path):
    rows = read_csv(path)
    key = {}
    for row in rows:
        sid = row.get("scenario_id", "")
        label = (row.get("adjudicated_label") or "").strip().lower()
        category = (row.get("adjudicated_category") or "NONE").strip()
        if not sid or sid in key:
            raise ValueError(f"Missing/duplicate key scenario_id: {sid!r}")
        if label not in ("positive", "negative"):
            raise ValueError(f"Unadjudicated key row: {sid}")
        if label == "positive" and (not category or category.upper() == "NONE"):
            raise ValueError(f"Positive scenario missing category: {sid}")
        if label == "negative" and category.upper() != "NONE":
            raise ValueError(f"Negative scenario must use NONE category: {sid}")
        key[sid] = label
    if len(key) != 60:
        raise ValueError(f"Expected 60 adjudicated scenarios; got {len(key)}.")
    return key


def weighted_median(values):
    if not values:
        return None
    values.sort(key=lambda pair: pair[0])
    total = sum(weight for _, weight in values)
    cutoff = total / 2
    cumulative = 0
    for value, weight in values:
        cumulative += weight
        if cumulative >= cutoff:
            return value
    return values[-1][0]


def metrics(rows, key, participant_weights=None, scenario_weights=None):
    counts = Counter()
    times = []
    for row in rows:
        pid, sid = row["participant_id"], row["scenario_id"]
        weight = 1
        if participant_weights is not None:
            weight *= participant_weights.get(pid, 0)
        if scenario_weights is not None:
            weight *= scenario_weights.get(sid, 0)
        if weight == 0:
            continue
        gold = key[sid]
        pred = row["predicted_label"].strip().lower()
        if pred not in ("positive", "negative"):
            raise ValueError(f"Invalid prediction for {pid}/{sid}: {pred}")
        if gold == "positive" and pred == "positive":
            counts["tp"] += weight
        elif gold == "positive":
            counts["fn"] += weight
        elif pred == "positive":
            counts["fp"] += weight
        else:
            counts["tn"] += weight
        raw_time = (row.get("time_seconds") or "").strip()
        if raw_time:
            try:
                value = float(raw_time)
            except ValueError as exc:
                raise ValueError(f"Invalid time for {pid}/{sid}") from exc
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"Non-finite or non-positive time for {pid}/{sid}")
            times.append((value, weight))
    tp, fp, fn, tn = (counts[x] for x in ("tp", "fp", "fn", "tn"))
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "recall": tp / (tp + fn) if tp + fn else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "median_time_seconds": weighted_median(times) if times else None,
    }


def validate_scenario_balance(rows, scenario_ids, expected_per_scenario):
    counts = Counter(row["scenario_id"] for row in rows)
    missing = [sid for sid in scenario_ids if counts[sid] == 0]
    incorrect = {sid: counts[sid] for sid in scenario_ids
                 if counts[sid] != expected_per_scenario}
    if missing or incorrect:
        raise ValueError(
            "Scenario allocation is unbalanced: "
            f"expected {expected_per_scenario} rows per scenario; "
            f"missing={missing}; observed_counts={incorrect}"
        )


def safe_difference(left, right):
    return left - right if left is not None and right is not None else None


def safe_ratio(numerator, denominator):
    return numerator / denominator if numerator is not None and denominator not in (None, 0) else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--submissions", required=True)
    parser.add_argument("--key", required=True, help="Private adjudicated CSV; never commit it")
    parser.add_argument("--out", default="crossed-bootstrap-results.json")
    parser.add_argument("--scenarios", default="docs/research/mind-forge-api-matrix/scenarios_blinded.json")
    parser.add_argument("--participants-per-group", type=int, default=60)
    parser.add_argument("--bootstrap", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=20261230)
    args = parser.parse_args()
    if args.bootstrap < 1000:
        raise ValueError("Use at least 1,000 bootstrap replicates.")
    if args.participants_per_group <= 0 or args.participants_per_group % 2:
        raise ValueError("participants-per-group must be a positive even number.")

    # Validate raw inputs before computing any statistic. The key stays private.
    from validate_submissions import validate_file
    from validate_ground_truth import read_csv as read_ground_truth, validate_ground_truth
    with open(args.scenarios, encoding="utf-8") as handle:
        scenario_ids = [item["scenario_id"] for item in json.load(handle)]
    ground_truth_rows = read_ground_truth(args.key)
    validate_ground_truth(ground_truth_rows, scenario_ids)
    validate_file(args.submissions)
    key = load_key(args.key)
    submissions = read_csv(args.submissions)
    required = {"participant_id", "group", "scenario_id", "predicted_label",
                "predicted_risk_id", "confidence", "time_seconds"}
    if not submissions or not required.issubset(submissions[0]):
        raise ValueError("Submission CSV is empty or missing required columns.")

    by_group = {g: defaultdict(list) for g in "ABC"}
    seen = set()
    participant_group = {}
    for row in submissions:
        group, pid, sid = row["group"], row["participant_id"], row["scenario_id"]
        if group not in ("A", "B", "C"):
            raise ValueError(f"Invalid group: {group}")
        if sid not in key:
            raise ValueError(f"Unknown/unadjudicated scenario: {sid}")
        if pid in participant_group and participant_group[pid] != group:
            raise ValueError(f"Participant appears in multiple groups: {pid}")
        participant_group[pid] = group
        if (pid, sid) in seen:
            raise ValueError(f"Duplicate participant/scenario row: {pid}/{sid}")
        seen.add((pid, sid))
        by_group[group][pid].append(row)

    for group in "ABC":
        people = by_group[group]
        if len(people) != args.participants_per_group:
            raise ValueError(f"Group {group}: expected {args.participants_per_group} participants, got {len(people)}")
        for pid, rows in people.items():
            if len(rows) != 30:
                raise ValueError(f"{pid}: expected 30 rows, got {len(rows)}")

    all_rows = {g: [r for rs in by_group[g].values() for r in rs] for g in "ABC"}
    expected_per_scenario = args.participants_per_group // 2
    for group in "ABC":
        validate_scenario_balance(all_rows[group], key, expected_per_scenario)
    observed = {g: metrics(all_rows[g], key) for g in "ABC"}
    scenario_ids = sorted(key)
    rng = random.Random(args.seed)
    samples = {
        "recall_C_minus_A": [],
        "recall_C_minus_B": [],
        "precision_C_minus_A": [],
        "median_time_ratio_C_over_A": [],
    }

    for _ in range(args.bootstrap):
        scenario_weights = Counter(rng.choices(scenario_ids, k=len(scenario_ids)))
        boot = {}
        for group in "ABC":
            pids = list(by_group[group])
            participant_weights = Counter(rng.choices(pids, k=len(pids)))
            rows = all_rows[group]
            boot[group] = metrics(rows, key, participant_weights, scenario_weights)
        a, b, c = boot["A"], boot["B"], boot["C"]
        if c["recall"] is not None and a["recall"] is not None:
            samples["recall_C_minus_A"].append(c["recall"] - a["recall"])
        if c["recall"] is not None and b["recall"] is not None:
            samples["recall_C_minus_B"].append(c["recall"] - b["recall"])
        if c["precision"] is not None and a["precision"] is not None:
            samples["precision_C_minus_A"].append(c["precision"] - a["precision"])
        if a["median_time_seconds"] and c["median_time_seconds"]:
            samples["median_time_ratio_C_over_A"].append(
                c["median_time_seconds"] / a["median_time_seconds"])

    def interval(values):
        return {"low_95": percentile(values, .025),
                "high_95": percentile(values, .975),
                "bootstrap_n": len(values)}

    result = {
        "study_id": "MF-API-MATRIX-EXP-001",
        "status": "exploratory_two_way_pigeonhole_bootstrap_not_confirmatory",
        "participants_per_group": args.participants_per_group,
        "participant_counts": {g: len(by_group[g]) for g in "ABC"},
        "row_counts": {g: len(all_rows[g]) for g in "ABC"},
        "metrics": observed,
        "contrasts": {
            "recall_C_minus_A": {
                "estimate": safe_difference(observed["C"]["recall"], observed["A"]["recall"]),
                "pigeonhole_bootstrap_ci": interval(samples["recall_C_minus_A"]),
            },
            "recall_C_minus_B": {
                "estimate": safe_difference(observed["C"]["recall"], observed["B"]["recall"]),
                "pigeonhole_bootstrap_ci": interval(samples["recall_C_minus_B"]),
            },
            "precision_C_minus_A": {
                "estimate": safe_difference(observed["C"]["precision"], observed["A"]["precision"]),
                "pigeonhole_bootstrap_ci": interval(samples["precision_C_minus_A"]),
            },
            "median_time_ratio_C_over_A": {
                "estimate": safe_ratio(observed["C"]["median_time_seconds"], observed["A"]["median_time_seconds"]),
                "pigeonhole_bootstrap_ci": interval(samples["median_time_ratio_C_over_A"]),
            },
        },
        "method": {
            "participant_resampling": "within each randomized group",
            "scenario_resampling": "60 scenario IDs globally, shared across groups",
            "row_weight": "participant multiplicity × scenario multiplicity",
            "seed": args.seed,
            "replicates": args.bootstrap,
        },
        "limitations": [
            "This is a two-way pigeonhole bootstrap sensitivity analysis, not a fitted crossed-effects GLMM.",
            "It does not establish causal validity, correct adjudication, or absence of protocol violations.",
            "The same scenario sample is shared across groups; participant samples are independent by group.",
            "Do not use this output as a confirmatory result without a prespecified model and independent statistical review.",
        ],
    }
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    print(json.dumps({"out": args.out, "participants": result["participant_counts"],
                      "status": result["status"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
