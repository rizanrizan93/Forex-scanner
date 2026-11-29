import json
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
from seed_combo import read_extended,btc,ln,sd,IDS,START,SPLIT,MID,END,MONTHS,mc
ROOT=Path('/mnt/data/r66')
# Fallback lets the growth engine start immediately after seed expiry, not only on graduation.
@njit
def run(a,seed,mask,rr,guard,graduate,wait_days,start,end):
 bal=100.;peak=100.;cp=100.;dd=0.;n=0;sn=0;busy=start-1;counts=np.zeros(3,np.int64);annual=np.full(15,100.);months=np.zeros(MONTHS,np.int64);records=np.empty((len(a)+len(seed),3));nr=0;deadline=start+wait_days*1440;handoff=deadline
 for row in seed:
  t,e,p,lo,hi,st,price,step,m=row
  if t<start or t<=busy or t>=deadline-4320 or t>=end-4320 or e>=end or m<0 or m>=MONTHS:continue
  risk=rr[0];dr=1-bal/cp
  if guard and dr>.25:risk*=.5 if dr<.4 else .2
  q=np.floor(min(bal*risk/st,bal*100/price,2000000)/step)*step
  if q<step:continue
  peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);v=q*p;records[nr,0]=e;records[nr,1]=v/bal;records[nr,2]=q*lo/bal;nr+=1;bal+=v;cp=max(cp,bal);peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=e;n+=1;sn+=1;counts[0]+=1;months[int(m)]+=1;annual[int(m)//12:]=bal
  if bal<=0:break
  if bal>=graduate:handoff=e;break
 if bal>0:
  for row in a:
   t,e,p,lo,hi,st,price,step,m,sym,mid=row
   if t<handoff or t<=busy or t>=end-17280 or e>=end or m<0 or m>=MONTHS:continue
   phase=0 if bal<3000 else (1 if bal<20000 else 2)
   if not mask[phase,int(mid)]:continue
   risk=rr[phase+1];dr=1-bal/cp
   if guard and dr>.25:risk*=.5 if dr<.4 else .2
   cap=2000000 if sym==0 else (2000 if sym==1 else 100)
   q=np.floor(min(bal*risk/st,bal*100/price,cap)/step)*step
   if q<step:continue
   peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);v=q*p;records[nr,0]=e;records[nr,1]=v/bal;records[nr,2]=q*lo/bal;nr+=1;bal+=v;cp=max(cp,bal);peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=e;n+=1;counts[int(sym)]+=1;months[int(m)]+=1;annual[int(m)//12:]=bal
   if bal<=0:break
 return bal,100*dd,n,sn,handoff,counts,annual,months,records[:nr]
def pack(r):return dict(balance=r[0],dd_proxy=r[1],baskets=r[2],seed_baskets=r[3],handoff=str(pd.Timestamp(int(r[4]),unit='m',tz='UTC')),symbols=r[5].tolist(),annual=r[6].tolist(),monthly=r[7].tolist())
def main():
 p={1:[],2:[]};seeds=None
 for sym in [0,1,2]:
  d=read_extended(sym)
  if sym==0:seeds=sd.seed_tapes(d)
  if sym<2:
   z=ln.gen(d,sym)
   for co in p:p[co]+=z[co]
  else:
   z=btc(d)
   for co in p:p[co].append(z[co])
  del d
 a={co:np.concatenate(v) for co,v in p.items()};a={co:v[np.lexsort((v[:,10],v[:,0]))] for co,v in a.items()};prior=json.loads((ROOT/'seed_combo_results.json').read_text())['rows'];base=json.loads((ROOT/'extended_screen_results.json').read_text())['rows'];sets=[]
 for r in prior:sets.append(r['modules'])
 for r in base:sets.append([r['modules']]*3)
 # Deduplicate configurations, keep training-only selection. No BTC tuning pre-2019.
 seen=set();cfg=[];params=sorted({s[:-1] for s in seeds});rng=np.random.default_rng(20261130)
 for i in range(2400):
  m=sets[i%len(sets)];s=params[i%len(params)];rr=[.025,.04,.05,.0475] if i%2 else [.035,.025,.04,.04];g=125;guard=bool(i//2%2);w=[0,30,90,180,365][i//4%5];key=str((m,s,rr,g,guard,w))
  if key in seen:continue
  seen.add(key);mask=np.array([[v in st for v in IDS] for st in m]);args=(mask,np.array(rr),guard,g,w);train=[pack(run(a[co],seeds[(*s,co)],*args,START,SPLIT)) for co in [1,2]];score=min(x['balance'] for x in train) if max(x['dd_proxy'] for x in train)<60 else -1;cfg.append((score,m,s,rr,g,guard,w,train))
 cfg.sort(key=lambda x:x[0],reverse=True);rows=[]
 for _,m,s,rr,g,guard,w,train in cfg[:40]:
  mask=np.array([[v in st or v==100 for v in IDS] for st in m]);args=(mask,np.array(rr),guard,g,w);row=dict(modules=m,seed=list(s),risk=rr,graduate=g,guard=guard,wait_days=w,train=train)
  for nm,b,e in [('holdout',SPLIT,MID),('continuous',START,END)]:
   vals=[run(a[co],seeds[(*s,co)],*args,b,e) for co in [1,2]];row[nm]=[pack(x) for x in vals]
   if nm=='continuous' and len(rows)<3:row['mc']=[mc(x[-1]) for x in vals]
  rows.append(row)
 report=dict(status='M1_FALLBACK_SCREEN_NOT_NATIVE',candidate_iterations=2400,unique_train_configs=len(cfg),costs=[1,2],finalists=len(rows),method='R37/R26/R29/R10 approximation, causal time-limited seed, single basket, 1:200, fixed caps, stop-first, DD proxy, no independent OOS or C#; inherited M1 costs.',rows=rows);(ROOT/'fallback_results.json').write_text(json.dumps(report,indent=2));print('DONE',len(cfg),flush=True)
if __name__=='__main__':main()
