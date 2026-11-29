"""R37-inspired seed and multi-basket lineage; independent approximation, not R66."""
import json,itertools,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
from r66_lineage_rebuild import gen,IDS,START,SPLIT,END,read,ARCH
from rizan_phase_a_tight_screen import outcomes
ROOT=Path(__file__).resolve().parent

def seed_tapes(d):
 t=d.index.asi8//60_000_000_000;o,h,l,c=[d[x].to_numpy() for x in ['open','high','low','close']];b=d.resample('5min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna();counts=d.close.resample('5min').count().reindex(b.index);at=b.index+pd.Timedelta(minutes=5);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);p=b.close.shift();atr=pd.concat([b.high-b.low,(b.high-p).abs(),(b.low-p).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();out={}
 for look,side,sl,tpR in [(16,-1,.75,2),(64,1,1.25,4),(64,1,1.25,6),(64,1,1.75,2),(64,1,1.75,6)]:
  br=b.close>b.high.shift().rolling(look).max() if side==1 else b.close<b.low.shift().rolling(look).min();valid=(ix<len(t))&(t[safe]==tm)&(counts.to_numpy()==5)&(tm>=START)&(tm<END)&(at.dayofweek<5)&br.to_numpy()&(atr.to_numpy()>0);k=np.flatnonzero(valid);ind=ix[k];m=(at.year.to_numpy()[k]-2012)*12+at.month.to_numpy()[k]-1
  for hold in [1440,4320]:
   for co in [1,2]:
    e,pnl,lo,hi,st=outcomes(ind,np.full(len(k),side,np.int64),atr.to_numpy()[k],sl,sl*tpR,hold,t,o,h,l,c,np.full(len(t),.00018*co));out[(look,side,sl,tpR,hold,co)]=np.column_stack([t[ind],e,pnl,lo,hi,st,o[ind],np.full(len(k),1000),m])
 print('SEED_TAPES',len(out),flush=True);return out

@njit
def run(a,seed,mask,th,risks,guard,cap,limit,start,end,seedrisk,graduate):
 bal=100.;peak=100.;cp=100.;dd=0.;cd=0.;n=0;overlap=0;months=np.zeros(84,np.int64);active=np.zeros(2,np.bool_);pos=np.zeros((2,6));margin=0.;risk=0.
 sn=0;handoff=-1.;busy=start-1.
 for row in seed:
  t,e,p,lo,hi,st,price,step,month=row
  if t<start or e>=end or t<=busy:continue
  rr=seedrisk
  if guard and 1-bal/cp>.25:rr*=.5 if 1-bal/cp<.4 else .2
  q=np.floor(min(bal*rr/st,bal*100/price,50000*cap)/step)*step
  if q<step:continue
  peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);margin=max(margin,q*price/200/bal);risk=max(risk,q*st/bal);bal+=q*p;cp=max(cp,bal);cd=max(cd,1-bal/cp);peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=e;n+=1;sn+=1;months[int(month)]+=1
  if bal<=0:break
  if bal>=graduate:handoff=e;break
 if handoff<0:return bal,100*dd,100*cd,n,overlap,100*margin,100*risk,months,sn,handoff
 for row in a:
  t,e,p,lo,hi,st,price,step,month,sym0,mid0=row
  if t<=handoff:continue
  if t>=end:break
  for k in range(2):
   s=-1
   for j in range(2):
    if active[j] and pos[j,0]<t and (s<0 or pos[j,0]<pos[s,0]):s=j
   if s<0:break
   bal+=pos[s,1];active[s]=False;cp=max(cp,bal);cd=max(cd,1-bal/cp);peak=max(peak,bal);dd=max(dd,1-bal/peak)
  if bal<=0:break
  if e>=end:continue
  sym=int(sym0);mid=int(mid0);num=int(active[0])+int(active[1]);phase=0 if bal<th[0] else (1 if bal<th[1] else 2)
  if active[sym] or num>=limit or not mask[phase,mid]:continue
  rr=risks[phase];dr=1-bal/cp
  if guard and dr>.25:rr*=.5 if dr<.4 else .2
  um=0.;ur=0.
  for j in range(2):
   if active[j]:um+=pos[j,4];ur+=pos[j,5]
  q=np.floor(min(bal*rr/st,max(0.,bal*.05-ur)/st,max(0.,bal*.5-um)*200/price,(50000 if sym==0 else 50)*cap)/step)*step
  if q<step:continue
  active[sym]=True;pos[sym,0]=e;pos[sym,1]=q*p;pos[sym,2]=q*lo;pos[sym,3]=q*hi;pos[sym,4]=q*price/200;pos[sym,5]=q*st
  lower=bal;upper=bal
  for j in range(2):
   if active[j]:lower+=pos[j,2];upper+=pos[j,3]
  peak=max(peak,upper);dd=max(dd,1-lower/peak);n+=1;overlap+=num>0;months[int(month)]+=1;margin=max(margin,(um+pos[sym,4])/bal);risk=max(risk,(ur+pos[sym,5])/bal)
 for k in range(2):
  s=-1
  for j in range(2):
   if active[j] and (s<0 or pos[j,0]<pos[s,0]):s=j
  if s<0:break
  bal+=pos[s,1];active[s]=False;cp=max(cp,bal);cd=max(cd,1-bal/cp);peak=max(peak,bal);dd=max(dd,1-bal/peak)
 return bal,100*dd,100*cd,n,overlap,100*margin,100*risk,months,sn,handoff

def pack(x):return dict(balance=x[0],dd_proxy_pct=x[1],closed_dd_pct=x[2],baskets=x[3],overlap=x[4],max_entry_margin_pct=x[5],max_planned_risk_pct=x[6],monthly=x[7].tolist(),seed_baskets=x[8],handoff_utc=None if x[9]<0 else str(pd.Timestamp(int(x[9]),unit='m',tz='UTC')))
def main():
 p={1:[],2:[]};d=read(0);seeds=seed_tapes(d);z=gen(d,0);del d
 for co in p:p[co]+=z[co]
 z=gen(read(1),1)
 for co in p:p[co]+=z[co]
 a={co:np.concatenate(p[co]) for co in p};a={co:v[np.lexsort((v[:,10],v[:,0]))] for co,v in a.items()};print('GROWTH_TAPES',[(co,len(v)) for co,v in a.items()],flush=True)
 base=json.loads((ROOT/'R66_MULTIBASKET_REBUILD_RESULTS.json').read_text())['rows'];params=sorted({key[:-1] for key in seeds});cfg=[]
 for b,s,sr,graduate in itertools.product(base,params,[.035,.05],[125,150]):
  args=(np.array([[int(m in z) for m in IDS] for z in b['modules']],np.int8),np.array(b['thresholds'],float),np.array(b['risks']),b['guard'],b['cap'],b['limit']);r={k:b[k] for k in ('modules','thresholds','risks','guard','cap','limit')};r.update(seed=list(s),seedrisk=sr,graduate=graduate);r['train']=[pack(run(a[co],seeds[(*s,co)],*args,START,SPLIT,sr,graduate)) for co in [1,2]];score=min(x['balance'] for x in r['train']) if max(x['dd_proxy_pct'] for x in r['train'])<60 else -1;cfg.append((score,r))
 cfg.sort(key=lambda x:x[0],reverse=True);rows=[]
 for _,r in cfg[:60]:
  args=(np.array([[int(m in z) for m in IDS] for z in r['modules']],np.int8),np.array(r['thresholds'],float),np.array(r['risks']),r['guard'],r['cap'],r['limit']);s=tuple(r['seed']);sr=r['seedrisk'];g=r['graduate'];r['holdout']=[pack(run(a[co],seeds[(*s,co)],*args,SPLIT,END,sr,g)) for co in (1,2)];r['continuous']=[pack(run(a[co],seeds[(*s,co)],*args,START,END,sr,g)) for co in (1,2)];rows.append(r)
 report=dict(status='APPROX_R37_SEED_OVERLAP_NOT_ORIGINAL_R66',method='R37 documented seed vectors, inferred causal breakout/timeout; partial R26/R29 definitions; one wallet, no deposit/reset, modeled costs, DD proxy. Training 2012-15, fresh wallet validation 2016-18, continuous Phase A. No native C# or MC.',archive_sha256=hashlib.sha256(ARCH.read_bytes()).hexdigest(),train_cases=len(cfg),finalists=len(rows),seed_tapes=len(seeds),rows=rows);(ROOT/'R66_SEED_OVERLAP_REBUILD_RESULTS.json').write_text(json.dumps(report,indent=2));print('BEST',[(r['continuous'][0]['balance'],r['continuous'][1]['balance'],r['continuous'][0]['dd_proxy_pct'],r['continuous'][1]['dd_proxy_pct'],r['continuous'][0]['baskets'],r['holdout'][0]['balance'],r['holdout'][1]['balance'],r['seed']) for r in rows[:10]],flush=True)
if __name__=='__main__':main()
