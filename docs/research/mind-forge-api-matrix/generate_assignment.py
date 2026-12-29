#!/usr/bin/env python3
"""Generate a private, stratified randomized assignment plan.

Requires a PRIVATELY stored expert-adjudicated CSV key with columns:
scenario_id,adjudicated_label,adjudicated_category.
Never commit the output plan or the completed key to the public repository.
"""
import argparse,csv,secrets
from pathlib import Path
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--key",required=True,help="Private expert-adjudicated CSV key")
 p.add_argument("--out",default="assignment-plan-private.csv")
 p.add_argument("--participants-per-group",type=int,default=60)
 a=p.parse_args()
 n=a.participants_per_group
 if n!=60:
  raise SystemExit("Current balanced schedule is defined for 60 participants per group.")
 positive=[];negative=[]
 with Path(a.key).open(newline="",encoding="utf-8-sig") as f:
  for row in csv.DictReader(f):
   label=(row.get("adjudicated_label") or "").strip().lower()
   if label=="positive":positive.append(row["scenario_id"])
   elif label=="negative":negative.append(row["scenario_id"])
   else:raise SystemExit(f"Unadjudicated/invalid label for {row.get('scenario_id')}")
 if len(positive)!=40 or len(negative)!=20:
  raise SystemExit(f"Expected 40 positive and 20 negative scenarios; got {len(positive)} and {len(negative)}.")
 rng=secrets.SystemRandom();rng.shuffle(positive);rng.shuffle(negative)
 slots=[f"P{i:03d}" for i in range(1,3*n+1)];rng.shuffle(slots)
 groups=["A"]*n+["B"]*n+["C"]*n;rng.shuffle(groups)
 out=[]
 for g in "ABC":
  members=[slots[i] for i,x in enumerate(groups) if x==g]
  if len(members)!=n:raise RuntimeError("Randomization did not preserve equal group sizes.")
  offset=ord(g)-ord("A")
  for j,pid in enumerate(members):
   pstart=(2*j+offset)%40
   nstart=(j+offset*7)%20
   chosen=[positive[(pstart+k)%40] for k in range(20)]
   chosen += [negative[(nstart+k)%20] for k in range(10)]
   rng.shuffle(chosen)
   out.append({"participant_id":pid,"group":g,"scenario_ids":";".join(chosen)})
 # Verify every scenario appears exactly 30 times in each group.
 for g in "ABC":
  rows=[r for r in out if r["group"]==g]
  counts={sid:0 for sid in positive+negative}
  for row in rows:
   ids=row["scenario_ids"].split(";")
   if len(ids)!=30 or len(set(ids))!=30:raise RuntimeError("Participant does not have 30 unique scenarios.")
   for sid in ids:counts[sid]+=1
  if set(counts.values())!={30}:raise RuntimeError(f"Unbalanced scenario exposure in group {g}: {set(counts.values())}")
 with Path(a.out).open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=["participant_id","group","scenario_ids"]);w.writeheader();w.writerows(out)
 print(f"Wrote private plan to {a.out}: 180 participants, 60/group, 20 positive + 10 negative per participant.")
 print("Each scenario appears exactly 30 times in each group. Do not commit or publish this file.")
if __name__=="__main__":main()
