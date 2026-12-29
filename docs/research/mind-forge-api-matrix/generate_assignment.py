#!/usr/bin/env python3
"""Generate a private randomized assignment plan. Output is NOT for the public repository."""
import argparse,csv,secrets
from pathlib import Path
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--out",default="assignment-plan-private.csv")
 p.add_argument("--participants-per-group",type=int,default=60)
 p.add_argument("--scenarios",type=int,default=60)
 a=p.parse_args()
 if a.scenarios%2: raise SystemExit("Scenario count must be even for this balanced block design.")
 n=a.participants_per_group; total=a.scenarios
 ids=[f"S-{i:03d}" for i in range(1,total+1)]
 secrets.SystemRandom().shuffle(ids)
 slots=[f"P{i:03d}" for i in range(1,3*n+1)]
 secrets.SystemRandom().shuffle(slots)
 groups=["A"]*n+["B"]*n+["C"]*n
 secrets.SystemRandom().shuffle(groups)
 # Build a separate balanced rotation for each condition; each scenario appears
 # exactly n/2 times per condition when n is even.
 out=[]
 for g in "ABC":
  members=[slots[i] for i,x in enumerate(groups) if x==g]
  if len(members)!=n: raise RuntimeError("Randomization did not preserve equal group sizes.")
  for j,pid in enumerate(members):
   start=(2*j+ord(g)-ord("A"))%total
   selected=[ids[(start+k)%total] for k in range(total//2)]
   out.append({"participant_id":pid,"group":g,"scenario_ids":";".join(selected)})
 with Path(a.out).open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=["participant_id","group","scenario_ids"]);w.writeheader();w.writerows(out)
 print(f"Wrote private assignment plan to {a.out}; do not commit or share the file.")
if __name__=="__main__":main()
