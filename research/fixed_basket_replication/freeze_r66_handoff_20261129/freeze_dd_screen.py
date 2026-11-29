"""Conditional late-phase experiment. Not R66 continuous or native execution."""
import argparse, hashlib, itertools, json, zipfile
from pathlib import Path
from r66_handoff_sensitivity import R9,R28,R21,EXPECTED,load,run,mc

def main():
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 assert hashlib.sha256(a.archive.read_bytes()).hexdigest()==EXPECTED
 with zipfile.ZipFile(a.archive) as z: inputs={c:load(z,c) for c in (1,2)}
 profiles={**R9,'R28_PARTIAL':R28,'R21_PARTIAL':R21};seed=1864411.39;rows=[]
 draws=(0.,.2,.4)
 for name,scale,guard in itertools.product(profiles,(.4,.55,.7,.85,1.),((.15,.35,.65,.25),(.15,.45,.8,.45),(.25,.35,.8,.25),(.25,.45,.65,.45))):
  scenarios=[]
  for c,d in itertools.product((1,2),draws):
   r,_=run(inputs[c],profiles[name],c,seed,guard,scale,d);scenarios.append(dict(cost=c,assumedHandoffDD=d,**r))
  rows.append(dict(profile=name,scale=scale,guard=guard,scenarios=scenarios,worstBalance=min(r['balance'] for r in scenarios),worstClosedDD=max(r['closedDD'] for r in scenarios)))
 eligible=[r for r in rows if r['worstClosedDD']<50]
 selected=sorted(eligible,key=lambda r:r['worstBalance'],reverse=True)[:3]
 selected+= [r for r in sorted(eligible,key=lambda r:(r['worstClosedDD'],-r['worstBalance']))[:3] if r not in selected]
 for r in selected:
  m=[]
  for s in r['scenarios']:
   c=s['cost'];d=s['assumedHandoffDD'];_,daily=run(inputs[c],profiles[r['profile']],c,seed,r['guard'],r['scale'],d)
   m.extend(dict(cost=c,assumedHandoffDD=d,**mc(daily,seed,b,301129+b)) for b in (20,60))
  r['mc']=m;r['worstMC']=max(x['ddAtLeast60Pct'] for x in m)
 out=dict(status='CONDITIONAL_FIXED_LEDGER_ONLY',archiveSHA256=EXPECTED,initialUSD=seed,assumedHandoffDD=list(draws),configurations=len(rows),historicalRuns=len(rows)*6,eligible=len(eligible),MCPaths=len(selected)*12*1000,selected=selected,allRows=rows,nativeReplayExecuted=False,earlyReplayExecuted=False,floatingDD=None)
 a.out.write_text(json.dumps(out,indent=2));print('COUNTS',len(rows),len(eligible),len(selected),out['MCPaths']);
 for r in selected: print(r['profile'],r['scale'],r['guard'],round(r['worstBalance']),round(r['worstClosedDD'],2),round(r['worstMC'],2),[(s['cost'],s['assumedHandoffDD'],round(s['balance']),round(s['closedDD'],2)) for s in r['scenarios']])
if __name__=='__main__': main()
