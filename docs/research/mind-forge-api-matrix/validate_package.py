#!/usr/bin/env python3
"""Validate only public-safe MF-API-MATRIX-EXP-001 materials (stdlib only)."""
import csv,json,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parent
def read_json(n):
 with (ROOT/n).open(encoding="utf-8") as f:return json.load(f)
def read_csv(n):
 with (ROOT/n).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
errors=[]
sc=read_json("scenarios_blinded.json")
ids=[x["scenario_id"] for x in sc]
if len(sc)!=60:errors.append(f"expected 60 scenarios, got {len(sc)}")
if len(set(ids))!=60:errors.append("scenario IDs are not unique")
for x in sc:
 if set(x)!={"scenario_id","title","participant_prompt","version"}:errors.append(f"unexpected or leaking fields in {x.get('scenario_id')}")
 if not x["scenario_id"].startswith("S-"):errors.append("non-neutral scenario ID")
 if any(k in x["scenario_id"] for k in ["API1","API2","API3","API4","API5","API6","API7","API8","API9","API10"]):errors.append("risk category leaks in scenario ID")
gt=read_csv("ground_truth-template.csv")
if len(gt)!=60:errors.append(f"expected 60 empty adjudication rows, got {len(gt)}")
if any(any(v for k,v in row.items() if k!="scenario_id") for row in gt):errors.append("public ground-truth template must remain empty")
mp=read_csv("mapping.csv")
if len(mp)!=10:errors.append(f"expected 10 mapping rows, got {len(mp)}")
b=len((ROOT/"condition-B-ssdf-cards.md").read_text(encoding="utf-8").split())
c=len((ROOT/"mapping.md").read_text(encoding="utf-8").split())
if abs(b-c)/c>.10:errors.append(f"B/C materials differ by >10% ({b} vs {c} words)")
if (ROOT/"ground_truth_restricted.json").exists():errors.append("private answer key must not be in public repo")
if (ROOT/"assignment-plan.csv").exists():errors.append("actual participant assignment must not be in public repo")
if errors:
 print("FAILED");[print("- "+e) for e in errors];sys.exit(1)
print("PUBLIC PACKAGE VALIDATION PASSED")
print(f"scenarios={len(sc)}; IDs neutral; key template empty; mapping rows={len(mp)}")
print(f"condition words B={b}, C={c}, difference={abs(b-c)/c:.1%}")
print("private answer key and participant assignment are not included")
