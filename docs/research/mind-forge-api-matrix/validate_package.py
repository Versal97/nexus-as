#!/usr/bin/env python3
"""Validate the static MF-API-MATRIX-EXP-001 research package (stdlib only)."""
import csv, json, pathlib, sys

ROOT=pathlib.Path(__file__).resolve().parent
def read_json(name):
    with (ROOT/name).open(encoding="utf-8") as f: return json.load(f)
def read_csv(name):
    with (ROOT/name).open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))

scenarios=read_json("scenarios_blinded.json")
key=read_json("ground_truth_restricted.json")
assignments=read_csv("assignment-plan.csv")
mapping=read_csv("mapping.csv")
b_words=len((ROOT/"condition-B-ssdf-cards.md").read_text(encoding="utf-8").split())
c_words=len((ROOT/"mapping.md").read_text(encoding="utf-8").split())
errors=[]
ids=[s["scenario_id"] for s in scenarios]
key_ids=[s["scenario_id"] for s in key]
if len(scenarios)!=60: errors.append(f"expected 60 scenarios, got {len(scenarios)}")
if sum(s["type"]=="positive" for s in scenarios)!=40: errors.append("expected 40 positive scenarios")
if sum(s["type"]=="negative_control" for s in scenarios)!=20: errors.append("expected 20 negative controls")
if len(set(ids))!=60: errors.append("scenario IDs are not unique")
if set(ids)!=set(key_ids): errors.append("blind scenario IDs and answer-key IDs differ")
if any(any(risk in sid for risk in [f"API{i}" for i in range(1,11)]) for sid in ids):
    errors.append("scenario IDs leak OWASP category")
if len(assignments)!=90: errors.append(f"expected 90 assignment slots, got {len(assignments)}")
groups={g:[r for r in assignments if r["group"]==g] for g in "ABC"}
for g,rows in groups.items():
    if len(rows)!=30: errors.append(f"group {g} should have 30 participants")
    freq={sid:0 for sid in ids}
    for row in rows:
        for sid in row["scenario_ids"].split(";"):
            if sid not in freq: errors.append(f"unknown scenario {sid} in group {g}")
            else: freq[sid]+=1
    if any(v!=15 for v in freq.values()):
        errors.append(f"group {g} scenario coverage not exactly 15 each")
if len(mapping)!=10: errors.append(f"expected 10 mapping rows, got {len(mapping)}")
if c_words==0 or abs(b_words-c_words)/c_words>0.10:
    errors.append(f"condition B/C word count differs by more than 10% ({b_words} vs {c_words})")
if errors:
    print("PACKAGE VALIDATION FAILED")
    for e in errors: print("- "+e)
    sys.exit(1)
print("PACKAGE VALIDATION PASSED")
print(f"scenarios={len(scenarios)} positive=40 negative=20")
print(f"participants={len(assignments)} groups=A:30,B:30,C:30")
print("scenario exposure=15 per scenario per group")
print(f"condition word counts B={b_words} C={c_words} diff={abs(b_words-c_words)/c_words:.1%}")
print("mapping rows=10; blind IDs do not expose OWASP category")
