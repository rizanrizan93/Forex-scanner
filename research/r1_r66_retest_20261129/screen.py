import json,zipfile,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
from r66_lineage_rebuild import M,IDS
import r66_lineage_rebuild as lineage
from rizan_phase_a_tight_screen import read,ARCH
from rizan_r66_reconstruction import T
lineage.END=T('2027-01-01')
START=T('2012-01-01');SPLIT=T('2016-01-01');MID=T('2019-01-01');HOLD=T('2023-01-01');END=T('2027-01-01')
@njit
def run(a,mask,risk,guard,begin,end):
 bal=100.;peak=100.;dd=0.;busy=-1.;n=0;gp=0.;gl=0.;months=np.zeros(180,np.int64);annual=np.full(15,100.);closedpeak=100.;cdd=0.;margin=0.
 for row in a:
  t,e,p,lo,hi,st,price,step,month,sym,mid=row
  if t<begin or e>=end or t<=busy or month<0 or month>=180:continue
  if not mask[int(mid)]:continue
  rr=risk;dr=1-bal/closedpeak
  if guard and dr>.25:rr*=.5 if dr<.4 else .2
  qty=np.floor(min(bal*rr/st,bal*100/price,(2000000 if sym==0 else 2000))/step)*step
  if qty<step:continue
  peak=max(peak,bal+qty*hi);dd=max(dd,1-(bal+qty*lo)/peak);margin=max(margin,qty*price/(200*bal));v=qty*p;bal+=v;closedpeak=max(closedpeak,bal);cdd=max(cdd,1-bal/closedpeak);peak=max(peak,bal);busy=e;n+=1;gp+=max(v,0);gl+=max(-v,0);months[int(month)]+=1;annual[int(month)//12:]=bal
  if bal<=0:break
 return bal,dd*100,cdd*100,n,gp/gl if gl else 0.,margin*100,months,annual

def pack(r):return dict(balance=r[0],dd_proxy=r[1],closed_dd=r[2],baskets=r[3],pf=r[4],max_margin=r[5],monthly=r[6].tolist(),annual=r[7].tolist())
def main():
 parts={1:[],2:[]};coverage={}
 for sym in (0,1):
  d=read(sym);coverage[str(sym)]=[len(d),str(d.index[0]),str(d.index[-1])];print('DATA',sym,coverage[str(sym)],flush=True);z=lineage.gen(d,sym);del d
  for co in parts:parts[co]+=z[co]
 a={co:np.concatenate(v) for co,v in parts.items()};a={co:v[np.lexsort((v[:,10],v[:,0]))] for co,v in a.items()};print('CANDIDATES',[(co,len(v)) for co,v in a.items()],flush=True)
 rng=np.random.default_rng(20261129);cfg=[]
 masks=[np.eye(len(IDS),dtype=np.bool_)[i] for i in range(len(IDS))]+[np.ones(len(IDS),np.bool_)]+[np.isin(IDS,rng.choice(IDS,size=int(rng.integers(2,12)),replace=False)) for _ in range(360)]
 for mask in masks:
  for risk in [.01,.025,.04,.05]:
   for guard in [False,True]:
    train=[pack(run(a[co],mask,risk,guard,START,SPLIT)) for co in [1,2]];score=min(x['balance'] for x in train) if max(x['dd_proxy'] for x in train)<60 else -1;cfg.append((score,mask,risk,guard,train))
 cfg.sort(key=lambda x:x[0],reverse=True);rows=[]
 for _,mask,risk,guard,train in cfg[:30]:
  row=dict(modules=[int(i) for i,m in zip(IDS,mask) if m],risk=risk,guard=guard,train=train)
  for label,b,e in [('holdout_2016_2018',SPLIT,MID),('holdout_2019_2022',MID,HOLD),('holdout_2023_2026',HOLD,END),('continuous',START,END)]:row[label]=[pack(run(a[co],mask,risk,guard,b,e)) for co in [1,2]]
  rows.append(row)
 result=dict(status='INDEPENDENT_M1_SCREEN_NOT_NATIVE',period='2012 through archive cutoff; no BTC',method='18 approximate R26/R29 module definitions from recovered r66_lineage_rebuild.py, original archive with corrected London clock, single basket, stop-first M1, per-order caps, 50% entry margin, fixed total fee estimates, no swap, DD excursion proxy, 2012-2015 selection; later windows not used in ranking.',coverage=coverage,configurations=len(cfg),cost_scenarios=2,archive_sha256=hashlib.file_digest(ARCH.open('rb'),'sha256').hexdigest(),rows=rows)
 Path('/mnt/data/r66/extended_screen_results.json').write_text(json.dumps(result,indent=2));print('TOP',json.dumps([{k:v for k,v in r.items() if k in ['modules','risk','guard','continuous']} for r in rows[:3]])[:10000],flush=True)
if __name__=='__main__':main()
