import json,zipfile,gzip,hashlib,io
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
import r66_lineage_rebuild as ln
import r66_seed_overlap_rebuild as sd
from rizan_phase_a_tight_screen import outcomes,read,ARCH
from rizan_r66_reconstruction import T
ROOT=Path('/mnt/data/r66');AR=ARCH.parent;NOV=AR/'RIZAN_NOVEMBER_REPLAY_AND_ENTRY_AUDIT_20261113.zip';START=T('2012-01-01');SPLIT=T('2016-01-01');MID=T('2019-01-01');END=T('2026-11-13 03:00');ln.END=END;sd.END=END
IDS=ln.IDS+[100];MONTHS=179

def read_extended(sym):
 with zipfile.ZipFile(NOV) as z:
  if sym<2:
   d=read(sym);s=['EURUSD','XAUUSD'][sym];x=pd.read_csv(z.open(f'november_research/data/broker/{s}_M1.csv'));x.index=pd.to_datetime(x.pop('timestamp'),utc=True);x=x[x.index>d.index[-1]]
   if sym==1:x['spread']=.26
   return pd.concat([d,x[d.columns]])
  raw=b''.join(zipfile.ZipFile(AR/f'RIZAN_BTC_RAW_20261113_PART_{i}.zip').read(f'BTCUSD_M1.csv.gz.part{i}') for i in [1,2]);assert hashlib.sha256(raw).hexdigest()=='cb2742468de731d3ac785e0ad2bd96d3f419bbbc8cbef1ec7eaefb083b7fd6b4';d=pd.read_csv(io.BytesIO(gzip.decompress(raw)),usecols=['timestamp','open','high','low','close']);d.index=pd.to_datetime(d.pop('timestamp'),utc=True);x=pd.read_csv(z.open('november_research/data/BTCUSD_BITSTAMP_EXTENSION.csv'));x.index=pd.to_datetime(x.pop('timestamp'),utc=True);return pd.concat([d,x.loc[x.index>d.index[-1],d.columns]])

def btc(d):
 # Independent M1 approximation of R10 V2 BTC H4 breakout vector from Program.cs.
 t=d.index.asi8//60_000_000_000;o,h,l,c=[d[x].to_numpy() for x in ['open','high','low','close']];b=d.resample('240min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna();counts=d.close.resample('240min').count().reindex(b.index);at=b.index+pd.Timedelta(hours=4);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);p=b.close.shift();atr=pd.concat([b.high-b.low,(b.high-p).abs(),(b.low-p).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();ema=b.close.ewm(span=300,adjust=False).mean();good=(ix<len(t))&(t[safe]==tm)&(counts.to_numpy()==240)&(tm<END)&(np.arange(len(b))>=301)&(b.close>b.high.shift().rolling(10).max())&(b.close>ema);k=np.flatnonzero(good);i=ix[k];m=(at.year.to_numpy()[k]-2012)*12+at.month.to_numpy()[k]-1;out={}
 for co in [1,2]:
  e,pnl,lo,hi,st=outcomes(i,np.ones(len(k),np.int64),atr.to_numpy()[k],1.25,8.,72*240,t,o,h,l,c,o*.0008*co);fund=o[i]*.0003*co*(e-t[i])/1440;out[co]=np.column_stack([t[i],e,pnl-fund,lo-fund,hi,st,o[i],np.full(len(k),.01),m,np.full(len(k),2),np.full(len(k),len(IDS)-1)])
 return out

@njit
def replay(a,seed,mask,risks,guard,graduate,start,end):
 bal=100.;peak=100.;cp=100.;dd=0.;cd=0.;busy=-1.;n=0;sn=0;handoff=-1.;monthly=np.zeros(MONTHS,np.int64);annual=np.full(15,100.);gross=0.;loss=0.;margin=0.;records=np.empty((len(a)+len(seed),3));nr=0;counts=np.zeros(3,np.int64)
 for row in seed:
  t,e,p,lo,hi,st,price,step,m=row
  if t<start or t>=end-4320 or e>=end or t<=busy:continue
  if m<0 or m>=MONTHS:continue
  rr=risks[0];dr=1-bal/cp
  if guard and dr>.25:rr*=.5 if dr<.4 else .2
  q=np.floor(min(bal*rr/st,bal*100/price,2000000)/step)*step
  if q<step:continue
  peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);margin=max(margin,q*price/(200*bal));v=q*p;records[nr,0]=e;records[nr,1]=v/bal;records[nr,2]=q*lo/bal;nr+=1;bal+=v;cp=max(cp,bal);cd=max(cd,1-bal/cp);peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=e;n+=1;sn+=1;counts[0]+=1;gross+=max(v,0);loss+=max(-v,0);monthly[int(m)]+=1;annual[int(m)//12:]=bal
  if bal<=0:break
  if bal>=graduate:handoff=e;break
 if handoff>=0:
  for row in a:
   t,e,p,lo,hi,st,price,step,m,sym,mid=row
   if t<=handoff or t<=busy or t>=end-17280 or e>=end or m<0 or m>=MONTHS:continue
   phase=0 if bal<3000 else (1 if bal<20000 else 2)
   if not mask[phase,int(mid)]:continue
   rr=risks[phase+1];dr=1-bal/cp
   if guard and dr>.25:rr*=.5 if dr<.4 else .2
   cap=2000000 if sym==0 else (2000 if sym==1 else 100)
   q=np.floor(min(bal*rr/st,bal*100/price,cap)/step)*step
   if q<step:continue
   peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);margin=max(margin,q*price/(200*bal));v=q*p;records[nr,0]=e;records[nr,1]=v/bal;records[nr,2]=q*lo/bal;nr+=1;bal+=v;cp=max(cp,bal);cd=max(cd,1-bal/cp);peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=e;n+=1;counts[int(sym)]+=1;gross+=max(v,0);loss+=max(-v,0);monthly[int(m)]+=1;annual[int(m)//12:]=bal
   if bal<=0:break
 return bal,100*dd,100*cd,n,sn,handoff,gross/loss if loss else 0.,100*margin,monthly,annual,counts,records[:nr]

def pack(x):return dict(balance=x[0],dd_proxy=x[1],closed_dd=x[2],baskets=x[3],seed_baskets=x[4],handoff_utc=None if x[5]<0 else str(pd.Timestamp(int(x[5]),unit='m',tz='UTC')),pf=x[6],margin=x[7],monthly=x[8].tolist(),annual=x[9].tolist(),symbol_counts=x[10].tolist())
def mc(rec):
 # Circular trade block bootstrap: resamples realized fractional PnL, not floating DD.
 if not len(rec):return None
 rng=np.random.default_rng(20261129);r=rec[:,1];n=len(r);out=[]
 for block in [5,20]:
  starts=rng.integers(0,n,size=(1000,(n+block-1)//block));idx=(starts[:,:,None]+np.arange(block))%n;z=r[idx.reshape(1000,-1)[:,:n]];log=np.cumsum(np.log(np.maximum(1e-15,1+z)),axis=1);peak=np.maximum.accumulate(np.maximum(log,0),axis=1);dd=1-np.exp(np.min(log-peak,axis=1));ending=100*np.exp(log[:,-1]);out.append(dict(block_trades=block,paths=1000,ending_q=np.quantile(ending,[.05,.5,.95]).tolist(),closed_dd_q=(100*np.quantile(dd,[.05,.5,.95])).tolist(),closed_dd_ge60=float(100*np.mean(dd>=.6))))
 return out

def main():
 parts={1:[],2:[]};coverage={};seeds=None
 for sym in [0,1,2]:
  d=read_extended(sym);assert d.index.is_unique and d.index.is_monotonic_increasing;coverage[str(sym)]=[len(d),str(d.index[0]),str(d.index[-1])];print('COVERAGE',sym,coverage[str(sym)],flush=True)
  if sym==0:seeds=sd.seed_tapes(d)
  if sym<2:
   z=ln.gen(d,sym)
   for co in parts:parts[co]+=z[co]
  else:
   z=btc(d)
   for co in parts:parts[co].append(z[co])
  del d
 a={co:np.concatenate(v) for co,v in parts.items()};a={co:v[np.lexsort((v[:,10],v[:,0]))] for co,v in a.items()};print('CANDIDATES',[(co,len(v)) for co,v in a.items()],flush=True)
 rng=np.random.default_rng(6637);params=sorted({k[:-1] for k in seeds});base=[[3,25],[19,22,50,51,53,59],[3,51,52,55,57,58,59]];cfg=[]
 for i in range(1600):
  sets=[list(s) for s in base];s=params[i%len(params)];rr=[.035,.04,.05,.0475] if i%2 else [.025,.025,.04,.04];g=125 if i%4<2 else 150;guard=bool(i//4%2)
  if i>=80:
   for k in range(3):
    for _ in range(int(rng.integers(1,4))):
     z=set(sets[k]);z.symmetric_difference_update([int(rng.choice(ln.IDS))]);sets[k]=sorted(z or {25})
  mask=np.array([[v in st for v in IDS] for st in sets]);train=[pack(replay(a[co],seeds[(*s,co)],mask,np.array(rr),guard,g,START,SPLIT)) for co in [1,2]];score=min(x['balance'] for x in train) if max(x['dd_proxy'] for x in train)<60 else -1;cfg.append((score,sets,s,rr,g,guard,train))
 cfg.sort(key=lambda x:x[0],reverse=True);rows=[]
 for _,sets,s,rr,g,guard,train in cfg[:40]:
  # BTC not tuned using pre-2019 returns: add exact documented vector to each phase after listing date; compare ablation.
  row=dict(modules=sets,seed=list(s),risk=rr,graduate=g,guard=guard,train=train)
  for label,enable in [('no_btc',False),('with_btc',True)]:
   mask=np.array([[v in st or (enable and v==100) for v in IDS] for st in sets]);args=(mask,np.array(rr),guard,g);row[label]={}
   for nm,b,e in [('holdout',SPLIT,MID),('continuous',START,END)]:
    vals=[replay(a[co],seeds[(*s,co)],*args,b,e) for co in [1,2]];row[label][nm]=[pack(x) for x in vals]
    if nm=='continuous' and len(rows)<3:row[label]['mc']=[mc(x[-1]) for x in vals]
  rows.append(row)
 result=dict(status='M1_APPROX_R37_R26_R29_R10_NOT_NATIVE',coverage=coverage,train_configs=len(cfg),costs=[1,2],finalists=len(rows),opportunities={str(co):len(v) for co,v in a.items()},method='Recovered lineage parameter vectors plus R37 seed and R10 BTC H4 breakout approximation; one basket global; chronological wallet; costs 1x/2x; fixed conservative embargo; no XAU/EUR swap; BTC approximate funding; no real tick/cTrader/native; proxy DD; post-2015 windows reused in prior research; no independent OOS claim.',rows=rows)
 (ROOT/'seed_combo_results.json').write_text(json.dumps(result,indent=2));print('FINISHED',flush=True)
if __name__=='__main__':main()
