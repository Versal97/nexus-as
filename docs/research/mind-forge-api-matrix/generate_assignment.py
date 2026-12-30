#!/usr/bin/env python3
"""Create a private balanced randomized assignment from an adjudicated key.

The completed key and generated assignment must remain outside the public repo.
"""
import argparse
import csv
import json
import os
import random
from pathlib import Path

from validate_ground_truth import read_csv, validate_ground_truth


def build_assignment(key_rows, rng):
    """Return a balanced plan; rng must provide shuffle()."""
    positive = []
    negative = []
    for row in key_rows:
        label = (row.get("adjudicated_label") or "").strip().lower()
        sid = (row.get("scenario_id") or "").strip()
        if label == "positive":
            positive.append(sid)
        elif label == "negative":
            negative.append(sid)
        else:
            raise ValueError(f"Unadjudicated/invalid label for {sid!r}")
    if len(positive) != 40 or len(negative) != 20:
        raise ValueError(
            f"Expected 40 positive and 20 negative scenarios; got {len(positive)} and {len(negative)}."
        )

    rng.shuffle(positive)
    rng.shuffle(negative)
    slots = [f"P{i:03d}" for i in range(1, 181)]
    rng.shuffle(slots)
    groups = ["A"] * 60 + ["B"] * 60 + ["C"] * 60
    rng.shuffle(groups)

    output = []
    for group in "ABC":
        members = [slots[i] for i, assigned in enumerate(groups) if assigned == group]
        if len(members) != 60:
            raise RuntimeError("Randomization did not preserve equal group sizes.")
        offset = ord(group) - ord("A")
        for index, participant_id in enumerate(members):
            positive_start = (2 * index + offset) % 40
            negative_start = (index + offset * 7) % 20
            selected = [positive[(positive_start + k) % 40] for k in range(20)]
            selected += [negative[(negative_start + k) % 20] for k in range(10)]
            rng.shuffle(selected)
            if len(selected) != 30 or len(set(selected)) != 30:
                raise RuntimeError("Participant does not have 30 unique scenarios.")
            output.append({
                "participant_id": participant_id,
                "group": group,
                "scenario_ids": ";".join(selected),
            })

    for group in "ABC":
        counts = {sid: 0 for sid in positive + negative}
        for row in output:
            if row["group"] != group:
                continue
            for sid in row["scenario_ids"].split(";"):
                counts[sid] += 1
        if set(counts.values()) != {30}:
            raise RuntimeError(f"Unbalanced scenario exposure in group {group}.")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key", required=True, help="Private completed adjudicated CSV")
    parser.add_argument("--scenarios", default="docs/research/mind-forge-api-matrix/scenarios_blinded.json")
    parser.add_argument("--out", default="assignment-plan-private.csv")
    args = parser.parse_args()

    with open(args.scenarios, encoding="utf-8") as handle:
        scenarios = json.load(handle)
    scenario_ids = [item["scenario_id"] for item in scenarios]
    key_rows = read_csv(args.key)
    validate_ground_truth(key_rows, scenario_ids)
    plan = build_assignment(key_rows, random.SystemRandom())

    # Exclusive creation prevents overwrites; mode 0600 restricts access on POSIX systems.
    descriptor = os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["participant_id", "group", "scenario_ids"])
        writer.writeheader()
        writer.writerows(plan)

    print(f"Wrote private plan to {args.out}: 180 participants, 60/group.")
    print("Each participant receives 20 positive and 10 negative scenarios.")
    print("Each scenario appears exactly 30 times in each group. Keep this file private.")


if __name__ == "__main__":
    main()
