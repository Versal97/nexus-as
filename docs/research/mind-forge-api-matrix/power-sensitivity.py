#!/usr/bin/env python3
"""Screening beta-binomial power sensitivity; not the final crossed-effects model.

Assumptions: participant-level recall variation is beta-distributed; each person
sees 20 positive scenarios; compare two independent groups with a two-sided
normal-approximation t threshold. Scenario-level random effects are omitted.
Use only to explore assumptions, not as the final power justification.
"""
import argparse,random,statistics,math
def run(n,p0,delta,rho,n_pos,reps,seed):
 rng=random.Random(seed);k=(1-rho)/rho if rho>0 else 1e9
 a0=p0*k;b0=(1-p0)*k;p1=min(.999,p0+delta);a1=p1*k;b1=(1-p1)*k
 reject=0
 for _ in range(reps):
  samples=[]
  for a,b in ((a0,b0),(a1,b1)):
   vals=[]
   for __ in range(n):
    ability=rng.betavariate(a,b)
    successes=sum(1 for ___ in range(n_pos) if rng.random()<ability)
    vals.append(successes/n_pos)
   samples.append(vals)
  x,y=samples;se=math.sqrt(statistics.variance(x)/n+statistics.variance(y)/n)
  stat=(statistics.mean(y)-statistics.mean(x))/se if se else 0
  if abs(stat)>2.002:reject+=1
 return reject/reps
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--reps",type=int,default=2000)
 ap.add_argument("--n-pos",type=int,default=20)
 ap.add_argument("--delta",type=float,default=.10)
 ap.add_argument("--seed",type=int,default=20261230)
 a=ap.parse_args()
 print("n_per_group,baseline_recall,participant_icc,estimated_power")
 for n,p,rho in [(30,.70,.10),(45,.70,.10),(60,.70,.10),(90,.60,.20)]:
  print(f"{n},{p:.2f},{rho:.2f},{run(n,p,a.delta,rho,a.n_pos,a.reps,a.seed+n+int(p*100)+int(rho*1000)):.3f}")
if __name__=="__main__":main()
