#!/usr/bin/env python3
"""Descriptive + participant-cluster bootstrap analysis for MF-API-MATRIX-EXP-001.

Input submissions.csv columns:
participant_id,group,scenario_id,predicted_label,predicted_risk_id,confidence,time_seconds
predicted_label: positive or negative. group: A, B, or C.

This script is an auditable descriptive/bootstrap aid, not a substitute for the
pre-specified mixed-effects confirmatory model or independent statistical review.
"""
import argparse, csv, json, random, statistics
from collections import defaultdict

def load_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def percentile(xs, p):
    xs = sorted(xs)
    if not xs: return None
    pos = (len(xs)-1)*p
    lo = int(pos); hi = min(lo+1, len(xs)-1)
    return xs[lo] + (xs[hi]-xs[lo])*(pos-lo)

def metrics(rows, key):
    tp=fp=fn=tn=0
    times=[]
    by_risk=defaultdict(lambda:[0,0])
    for r in rows:
        gold=key[r["scenario_id"]]["gold_label"]
        pred=r["predicted_label"].strip().lower()
        if pred not in ("positive","negative"):
            raise ValueError(f"Invalid predicted_label for {r['scenario_id']}: {pred}")
        if gold=="positive":
            by_risk[key[r["scenario_id"]]["risk_id"]][1]+=1
            if pred=="positive":
                tp+=1; by_risk[key[r["scenario_id"]]["risk_id"]][0]+=1
            else: fn+=1
        else:
            if pred=="positive": fp+=1
            else: tn+=1
        if r.get("time_seconds"):
            times.append(float(r["time_seconds"]))
    recall=tp/(tp+fn) if tp+fn else None
    precision=tp/(tp+fp) if tp+fp else None
    return {"tp":tp,"fp":fp,"fn":fn,"tn":tn,"recall":recall,"precision":precision,
            "median_time_seconds":statistics.median(times) if times else None,
            "category_recall":{k:(v[0]/v[1] if v[1] else None) for k,v in sorted(by_risk.items())}}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--submissions",required=True)
    ap.add_argument("--key",required=True,help="Restricted ground_truth_restricted.json")
    ap.add_argument("--out",default="analysis-results.json")
    ap.add_argument("--bootstrap",type=int,default=5000)
    ap.add_argument("--seed",type=int,default=20261230)
    args=ap.parse_args()
    submissions=load_csv(args.submissions)
    with open(args.key,encoding="utf-8") as f: key={x["scenario_id"]:x for x in json.load(f)}
    required={"participant_id","group","scenario_id","predicted_label","predicted_risk_id","confidence","time_seconds"}
    if not submissions or not required.issubset(submissions[0]):
        raise ValueError("Submission CSV is empty or missing required columns.")
    participants=defaultdict(list)
    seen=set()
    for r in submissions:
        if r["group"] not in ("A","B","C"): raise ValueError("group must be A/B/C")
        if r["scenario_id"] not in key: raise ValueError(f"Unknown scenario_id {r['scenario_id']}")
        pair=(r["participant_id"],r["scenario_id"])
        if pair in seen: raise ValueError(f"Duplicate participant/scenario row: {pair}")
        seen.add(pair); participants[(r["group"],r["participant_id"])].append(r)
    grouped={g:[] for g in "ABC"}
    for (g,pid),rs in participants.items(): grouped[g].append((pid,rs))
    for g in "ABC":
        if not grouped[g]: raise ValueError(f"No observations for group {g}")
    observed={g:metrics([r for _,rs in grouped[g] for r in rs],key) for g in "ABC"}
    rng=random.Random(args.seed)
    diffs_ca=[]; diffs_cb=[]; precision_ca=[]; time_ratios=[]
    for _ in range(args.bootstrap):
        sampled={}
        for g in "ABC":
            pool=grouped[g]
            draw=[rng.choice(pool)[1] for __ in range(len(pool))]
            sampled[g]=metrics([r for part in draw for r in part],key)
        if sampled["C"]["recall"] is not None and sampled["A"]["recall"] is not None:
            diffs_ca.append(sampled["C"]["recall"]-sampled["A"]["recall"])
        if sampled["C"]["recall"] is not None and sampled["B"]["recall"] is not None:
            diffs_cb.append(sampled["C"]["recall"]-sampled["B"]["recall"])
        if sampled["C"]["precision"] is not None and sampled["A"]["precision"] is not None:
            precision_ca.append(sampled["C"]["precision"]-sampled["A"]["precision"])
        ta=sampled["A"]["median_time_seconds"]; tc=sampled["C"]["median_time_seconds"]
        if ta and tc: time_ratios.append(tc/ta)
    def ci(xs):
        return {"low_95":percentile(xs,.025),"high_95":percentile(xs,.975),"bootstrap_n":len(xs)}
    result={
      "study_id":"MF-API-MATRIX-EXP-001",
      "status":"descriptive_analysis_only_not_confirmatory",
      "participant_counts":{g:len(grouped[g]) for g in "ABC"},
      "row_counts":{g:sum(len(rs) for _,rs in grouped[g]) for g in "ABC"},
      "metrics":observed,
      "contrasts":{
        "recall_C_minus_A":{"estimate":(observed["C"]["recall"]-observed["A"]["recall"]) if observed["C"]["recall"] is not None and observed["A"]["recall"] is not None else None,"cluster_bootstrap_ci":ci(diffs_ca)},
        "recall_C_minus_B":{"estimate":(observed["C"]["recall"]-observed["B"]["recall"]) if observed["C"]["recall"] is not None and observed["B"]["recall"] is not None else None,"cluster_bootstrap_ci":ci(diffs_cb)},
        "precision_C_minus_A":{"estimate":(observed["C"]["precision"]-observed["A"]["precision"]) if observed["C"]["precision"] is not None and observed["A"]["precision"] is not None else None,"cluster_bootstrap_ci":ci(precision_ca)},
        "median_time_ratio_C_over_A":{"estimate":(observed["C"]["median_time_seconds"]/observed["A"]["median_time_seconds"]) if observed["C"]["median_time_seconds"] and observed["A"]["median_time_seconds"] else None,"cluster_bootstrap_ci":ci(time_ratios)}
      },
      "notes":[
        "Bootstrap resamples participants within groups; it does not fully replace a prespecified crossed participant/scenario mixed-effects model.",
        "Category-level metrics are descriptive and may be unstable with small counts.",
        "Do not interpret the protocol thresholds as evidence until independent statistical review and all protocol gates are met."
      ]
    }
    with open(args.out,"w",encoding="utf-8") as f: json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({"out":args.out,"participants":result["participant_counts"],"rows":result["row_counts"],"status":result["status"]},ensure_ascii=False,indent=2))

if __name__=="__main__": main()
