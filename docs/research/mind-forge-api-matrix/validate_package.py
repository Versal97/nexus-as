#!/usr/bin/env python3
"""Validate public-safe MF-API-MATRIX-EXP-001 materials (Python stdlib only)."""
import csv
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
EXPECTED = {
    "API1:2023": "Broken Object Level Authorization",
    "API2:2023": "Broken Authentication",
    "API3:2023": "Broken Object Property Level Authorization",
    "API4:2023": "Unrestricted Resource Consumption",
    "API5:2023": "Broken Function Level Authorization",
    "API6:2023": "Unrestricted Access to Sensitive Business Flows",
    "API7:2023": "Server Side Request Forgery",
    "API8:2023": "Security Misconfiguration",
    "API9:2023": "Improper Inventory Management",
    "API10:2023": "Unsafe Consumption of APIs",
}
MAPPING_COLUMNS = [
    "owasp_id", "owasp_name", "mapping_status", "nist_tasks",
    "analytical_rationale", "uncertainty", "limitations",
]


def read_json(name):
    with (ROOT / name).open(encoding="utf-8") as handle:
        return json.load(handle)


def read_csv(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


errors = []
scenarios = read_json("scenarios_blinded.json")
scenario_ids = [item.get("scenario_id") for item in scenarios]
if len(scenarios) != 60:
    errors.append(f"expected 60 scenarios, got {len(scenarios)}")
if len(set(scenario_ids)) != 60:
    errors.append("scenario IDs are not unique")
for item in scenarios:
    if set(item) != {"scenario_id", "title", "participant_prompt", "version"}:
        errors.append(f"unexpected fields or possible answer leakage in {item.get('scenario_id')}")
    if not str(item.get("scenario_id", "")).startswith("S-"):
        errors.append("non-neutral scenario ID")
    if item.get("version") != "2.0":
        errors.append(f"unexpected scenario version in {item.get('scenario_id')}")
    if not item.get("title") or not item.get("participant_prompt"):
        errors.append(f"empty participant material in {item.get('scenario_id')}")

ground_truth = read_csv("ground_truth-template.csv")
if len(ground_truth) != 60:
    errors.append(f"expected 60 empty adjudication rows, got {len(ground_truth)}")
if any(any(value for key, value in row.items() if key != "scenario_id")
       for row in ground_truth):
    errors.append("public ground-truth template must remain empty")

mapping_path = ROOT / "mapping.csv"
with mapping_path.open(encoding="utf-8-sig", newline="") as handle:
    reader = csv.DictReader(handle)
    if reader.fieldnames != MAPPING_COLUMNS:
        errors.append(f"mapping.csv columns are invalid: {reader.fieldnames}")
    mapping = list(reader)
if len(mapping) != 10:
    errors.append(f"expected 10 mapping rows, got {len(mapping)}")
seen_mapping_ids = set()
for row in mapping:
    risk_id = row.get("owasp_id")
    if risk_id in seen_mapping_ids:
        errors.append(f"duplicate mapping row: {risk_id}")
    seen_mapping_ids.add(risk_id)
    if risk_id not in EXPECTED:
        errors.append(f"unknown OWASP ID: {risk_id}")
        continue
    if row.get("owasp_name") != EXPECTED[risk_id]:
        errors.append(f"OWASP name/column mismatch for {risk_id}")
    if not (row.get("mapping_status") or "").startswith("Косвенная"):
        errors.append(f"mapping must remain explicitly indirect: {risk_id}")
    if not re.fullmatch(r"(?:(?:PO|PS|PW|RV)\.\d+\.\d+)(?:; (?:(?:PO|PS|PW|RV)\.\d+\.\d+))*",
                        row.get("nist_tasks", "")):
        errors.append(f"invalid NIST task identifier list for {risk_id}")
    for field in ("analytical_rationale", "uncertainty", "limitations"):
        if not (row.get(field) or "").strip():
            errors.append(f"empty {field} for {risk_id}")
if seen_mapping_ids != set(EXPECTED):
    errors.append("mapping does not contain exactly the ten OWASP 2023 risks")

b_words = len((ROOT / "condition-B-ssdf-cards.md").read_text(encoding="utf-8").split())
c_words = len((ROOT / "mapping.md").read_text(encoding="utf-8").split())
if abs(b_words - c_words) / max(c_words, 1) > 0.10:
    errors.append(f"B/C materials differ by >10% ({b_words} vs {c_words} words)")

assignment_template = read_csv("assignment-plan-template.csv")
if assignment_template:
    errors.append("public assignment-plan template must contain headers only")
submissions_template = read_csv("submissions-template.csv")
if submissions_template:
    errors.append("public submissions template must contain headers only")

for forbidden in (
    "ground_truth_restricted.json",
    "ground_truth_private.csv",
    "assignment-plan-private.csv",
    "assignment-plan.csv",
):
    if (ROOT / forbidden).exists():
        errors.append(f"private study artifact must not be in public repo: {forbidden}")

if errors:
    print("FAILED")
    for error in errors:
        print("- " + error)
    sys.exit(1)

print("PUBLIC PACKAGE VALIDATION PASSED")
print(f"scenarios={len(scenarios)}; neutral IDs; empty key template; mapping rows={len(mapping)}")
print(f"condition words B={b_words}, C={c_words}, difference={abs(b_words-c_words)/max(c_words, 1):.1%}")
print("private answer key, actual participant assignment and submissions are not included")
