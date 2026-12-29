#!/usr/bin/env python3
"""Descriptive participant-cluster bootstrap for MF-API-MATRIX-EXP-001.

The private adjudicated key is CSV with columns:
scenario_id,adjudicated_label,adjudicated_category
The public repository intentionally contains only an empty key template.
This script is descriptive; it does not replace the preregistered mixed model.
"""
import argparse,csv,json,random,statistics
from collections import defaultdict

def read_csv(path):
    with open(path,newline="",encoding="utf-8-sig") as f:return list(csv.DictReader(f))
def percentile(xs,p):
    xs=sorted(xs)
    if not xs:return None
    pos=(len(xs)-1)*p;lo=int(pos);hi=min(lo+1,len(xs)-1)
    return xs[lo]+(xs[hi]-xs[lo])*(pos-lo)
def load_key(path):
    rows=read_csv(path);key={}
    for r in rows:
        label=(r.get("adjudicated_label") or "").strip().lower()
        if label not in ("positive","negative"):raise ValueError(f"Unadjudicated key row: {r.get('scenario_id')}")
        category=(r.get("adjudicated_category") or "NONE").strip()
        if label=="positive" and category=="NONE":raise ValueError(f"Positive scenario missing category: {r.get('scenario_id')}")
        key[r["scenario_id"]]={"gold_label":label,"risk_id":category}
    return key
def metrics(rows,key):
    tp=fp=fn=tn=0;times=[];cat=defaultdict(lambda:[0,0]);cat_correct=cat_total=0
    for r in rows:
        gold=key[r["scenario_id"]];pred=r["predicted_label"].strip().lower()
        if pred not in ("positive","negative"):raise ValueError(f"Invalid prediction: {pred}")
        if gold["gold_label"]=="positive":
            cat[gold["risk_id"]][1]+=1
            if pred=="positive":
                tp+=1;cat[gold["risk_id"]][0]+=1
                cat_total+=1
                if (r.get("predicted_risk_id") or "").strip()==gold["risk_id"]:cat_correct+=1
            else:fn+=1
        elif pred=="positive":fp+=1
        else:tn+=1
        if r.get("time_seconds"):times.append(float(r["time_seconds"]))
    return {"tp":tp,"fp":fp,"fn":fn,"tn":tn,
      "recall":tp/(tp+fn) if tp+fn else None,
      "precision":tp/(tp+fp) if tp+fp else None,
      "positive_category_accuracy":cat_correct/cat_total if cat_total else None,
      "median_time_seconds":statistics.median(times) if times else None,
      "category_recall":{k:(v[0]/v[1] if v[1] else None) for k,v in sorted(cat.items())}}
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--submissions",required=True)
    ap.add_argument("--key",required=True,help="Private adjudicated CSV; never commit it")
    ap.add_argument("--out",default="analysis-results.json")
    ap.add_argument("--participants-per-group",type=int,default=60)
    ap.add_argument("--bootstrap",type=int,default=5000)
    ap.add_argument("--seed",type=int,default=20261230)
    a=ap.parse_args()
    submissions=read_csv(a.submissions);key=load_key(a.key)
    required={"participant_id","group","scenario_id","predicted_label","predicted_risk_id","confidence","time_seconds"}
    if not submissions or not required.issubset(submissions[0]):raise ValueError("Submission CSV is empty or missing columns.")
    participants=defaultdict(list);seen=set();pid_group={}
    for r in submissions:
        g=r["group"];pid=r["participant_id"];sid=r["scenario_id"]
        if g not in "ABC" or len(g)!=1:raise ValueError("group must be A/B/C")
        if sid not in key:raise ValueError(f"Unknown or unadjudicated scenario: {sid}")
        if pid in pid_group and pid_group[pid]!=g:raise ValueError(f"Participant assigned to multiple groups: {pid}")
        pid_group[pid]=g
        pair=(pid,sid)
        if pair in seen:raise ValueError(f"Duplicate participant/scenario row: {pair}")
        seen.add(pair);participants[(g,pid)].append(r)
    grouped={g:[] for g in "ABC"}
    for (g,pid),rs in participants.items():
        if len(rs)!=30:raise ValueError(f"{pid} has {len(rs)} rows; expected 30.")
        grouped[g].append((pid,rs))
    for g in "ABC":
        if len(grouped[g])!=a.participants_per_group:raise ValueError(f"Group {g} has {len(grouped[g])} participants; expected {a.participants_per_group}.")
    observed={g:metrics([r for _,rs in grouped[g] for r in rs],key) for g in "ABC"}
    rng=random.Random(a.seed);ca=[];cb=[];pca=[];tr=[]
    for _ in range(a.bootstrap):
        sm={}
        for g in "ABC":
            pool=grouped[g];draw=[rng.choice(pool)[1] for __ in range(len(pool))]
            sm[g]=metrics([r for part in draw for r in part],key)
        if sm["C"]["recall"] is not None and sm["A"]["recall"] is not None:ca.append(sm["C"]["recall"]-sm["A"]["recall"])
        if sm["C"]["recall"] is not None and sm["B"]["recall"] is not None:cb.append(sm["C"]["recall"]-sm["B"]["recall"])
        if sm["C"]["precision"] is not None and sm["A"]["precision"] is not None:pca.append(sm["C"]["precision"]-sm["A"]["precision"])
        if sm["A"]["median_time_seconds"] and sm["C"]["median_time_seconds"]:tr.append(sm["C"]["median_time_seconds"]/sm["A"]["median_time_seconds"])
    ci=lambda xs:{"low_95":percentile(xs,.025),"high_95":percentile(xs,.975),"bootstrap_n":len(xs)}
    delta=lambda x,y:(x-y) if x is not None and y is not None else None
    result={"study_id":"MF-API-MATRIX-EXP-001","status":"descriptive_bootstrap_not_confirmatory",
      "participant_counts":{g:len(grouped[g]) for g in "ABC"},
      "row_counts":{g:sum(len(rs) for _,rs in grouped[g]) for g in "ABC"},
      "metrics":observed,
      "contrasts":{
       "recall_C_minus_A":{"estimate":observed["C"]["recall"]-observed["A"]["recall"],"cluster_bootstrap_ci":ci(ca)},
       "recall_C_minus_B":{"estimate":observed["C"]["recall"]-observed["B"]["recall"],"cluster_bootstrap_ci":ci(cb)},
       "precision_C_minus_A":{"estimate":delta(observed["C"]["precision"],observed["A"]["precision"]),"cluster_bootstrap_ci":ci(pca)},
       "median_time_ratio_C_over_A":{"estimate":observed["C"]["median_time_seconds"]/observed["A"]["median_time_seconds"] if observed["A"]["median_time_seconds"] else None,"cluster_bootstrap_ci":ci(tr)}},
      "notes":["Bootstrap resamples participants within groups; it does not replace a prespecified crossed participant/scenario mixed-effects model.",
       "Category-level metrics are descriptive and may be unstable.",
       "Do not interpret thresholds as evidence until independent statistical review and all protocol gates are met."]}
    with open(a.out,"w",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({"out":a.out,"participants":result["participant_counts"],"status":result["status"]},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
