"""Independent approximation using documented R26/R29 parameters; not R66 parity."""
import json,hashlib
import numpy as np,pandas as pd
from numba import njit
from rizan_phase_a_tight_screen import outcomes,read,ARCH,ROOT
from rizan_r66_reconstruction import T
START=T('2012-01-01'); SPLIT=T('2016-01-01'); END=T('2019-01-01')
M={3:(0,240,15,50,'counter_sweep','compression',1.5,4,36),6:(0,240,10,150,'sweep','expansion',1.5,4,36),7:(0,240,20,80,'breakout','expansion',1,6,36),15:(0,240,10,50,'breakout','compression',1,3,12),19:(1,240,10,50,'pullback','compression',.6,2,12),22:(1,240,10,50,'sweep','expansion',.6,2,12),25:(1,240,10,150,'breakout','compression',.6,2,12),26:(1,240,10,150,'breakout','compression',1,5,24),50:(1,60,10,50,'pullback','compression',1.5,4,24),51:(1,60,10,150,'breakout','compression',1.5,4,24),52:(1,60,10,50,'breakout','compression',1.5,4,24),53:(1,60,10,150,'breakout','expansion',1.5,4,24),54:(1,60,10,50,'breakout','expansion',1.5,4,24),55:(1,60,10,150,'breakout','compression',1,3,12),56:(1,60,10,50,'breakout','compression',1,3,12),57:(1,30,10,150,'counter_sweep','expansion',1.5,4,24),58:(1,30,10,50,'counter_sweep','expansion',1.5,4,24),59:(1,60,10,50,'sweep','compression',1.5,4,24)}
IDS=list(M)
def gen(d,sym):
 t=d.index.asi8//60_000_000_000;o,h,l,c=[d[x].to_numpy() for x in ['open','high','low','close']];cost=np.full(len(d),.00018) if sym==0 else np.maximum(d.spread.to_numpy(),.26)+.10; parts={1:[],2:[]}
 for mid,(s,tf,look,ema,fam,reg,sl,tp,hold) in M.items():
  if sym!=s:continue
  b=d.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna();ct=d.close.resample(f'{tf}min').count().reindex(b.index);at=b.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);p=b.close.shift();atr=pd.concat([b.high-b.low,(b.high-p).abs(),(b.low-p).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();median=atr.shift().rolling(50).median();trend=b.close.ewm(span=ema,adjust=False).mean();top=b.high.shift().rolling(look).max();bot=b.low.shift().rolling(look).min();up=b.close>trend;down=b.close<trend
  if fam=='breakout':buy=(b.close>top)&up;sell=(b.close<bot)&down
  elif fam=='pullback':buy=(b.low<trend)&up&(b.close>b.open);sell=(b.high>trend)&down&(b.close<b.open)
  else:
   buy=(b.low<bot)&(b.close>bot);sell=(b.high>top)&(b.close<top)
   if fam=='sweep':buy=buy&up;sell=sell&down
   else:buy=buy&down;sell=sell&up
  side=np.where(buy,1,np.where(sell,-1,0));good=(ix<len(t))&(t[safe]==tm)&(ct.to_numpy()==tf)&(tm>=START)&(tm<END)&(at.dayofweek<5)&(side!=0)&(atr.to_numpy()>0)&((atr<=median) if reg=='compression' else (atr>median));k=np.flatnonzero(good);ind=ix[k];ss=side[k].astype(np.int64);aa=atr.to_numpy()[k];m=(at.year.to_numpy()[k]-2012)*12+at.month.to_numpy()[k]-1
  for co in [1,2]:
   e,pnl,lo,hi,st=outcomes(ind,ss,aa,sl,tp,hold*tf,t,o,h,l,c,cost*co);parts[co].append(np.column_stack([t[ind],e,pnl,lo,hi,st,o[ind],np.full(len(k),1000 if sym==0 else 1),m,np.full(len(k),sym),np.full(len(k),IDS.index(mid))]))
  print('module',mid,'candidates',len(k),flush=True)
 return parts
@njit
def replay(a,masks,th,risks,guard,cap,start,end):
 bal=100.;peak=100.;dd=0.;busy=-1.;n=0;gross=0.;loss=0.;months=np.zeros(84,np.int64)
 for row in a:
  t,e,p,lo,hi,st,price,step,month,sym,mid=row
  if t<start or e>=end or t<=busy:continue
  phase=0 if bal<th[0] else (1 if bal<th[1] else 2)
  if masks[phase,int(mid)]==0:continue
  dr=1-bal/peak;rr=risks[phase]
  if guard and dr>.25:rr*=.5 if dr<.4 else .2
  q=np.floor(min(bal*rr/st,bal*100/price,(50000 if sym==0 else 50)*cap)/step)*step
  if q<step:continue
  peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);v=q*p;bal+=v;peak=max(peak,bal);busy=e;n+=1;gross+=max(v,0);loss+=max(-v,0);months[int(month)]+=1
  if bal<=0:break
 return bal,dd*100,n,gross/loss if loss else 0.,months

def met(x):return dict(balance=x[0],dd_proxy_pct=x[1],baskets=x[2],pf=x[3],monthly=x[4].tolist())
def main():
 p={1:[],2:[]}
 for sym in [0,1]:
  z=gen(read(sym),sym)
  for co in p:p[co]+=z[co]
 a={co:np.concatenate(p[co]) for co in p};a={co:v[np.lexsort((v[:,10],v[:,0]))] for co,v in a.items()};rng=np.random.default_rng(66);configs=[]
 for idx in range(2400):
  sets=[[19,22],[7,15,25,55],[7,15,25,50]] if idx<48 else [sorted(rng.choice(IDS,size=int(rng.integers(3,10)),replace=False).tolist()) for _ in range(3)];mask=np.array([[int(i in z) for i in IDS] for z in sets],np.int8);th=np.array([[125,1000],[400,3000],[1000,10000],[3000,20000]][idx%4],float);risk=np.array([[.025,.04,.05],[.05,.05,.05],[.04,.05,.0475]][(idx//4)%3]);g=bool((idx//12)%2);cap=40 if (idx//24)%2 else 1;m=[met(replay(a[co],mask,th,risk,g,cap,START,SPLIT)) for co in (1,2)];configs.append((min(x['balance'] for x in m) if max(x['dd_proxy_pct'] for x in m)<60 else -1,dict(modules=sets,thresholds=th.tolist(),risks=risk.tolist(),guard=g,cap=cap,train=m)))
 configs.sort(key=lambda x:x[0],reverse=True);rows=[]
 for _,r in configs[:30]:
  mask=np.array([[int(i in z) for i in IDS] for z in r['modules']],np.int8);args=(mask,np.array(r['thresholds']),np.array(r['risks']),r['guard'],r['cap']);r['holdout']=[met(replay(a[co],*args,SPLIT,END)) for co in (1,2)];r['continuous']=[met(replay(a[co],*args,START,END)) for co in (1,2)];rows.append(r)
 report=dict(status='APPROX_LINEAGE_NOT_ORIGINAL_R66',method='18 recovered EUR/XAU parameter definitions; approximate signals and regime formulas; single basket, M1 stop-first, modeled fees, hypothetical cap40, DD proxy; separate fresh-wallet validation 2016-18; no native C# or MC.',source_commit='27be3abfe32545bf5c84e5758a2960c38564091a',archive_sha256=hashlib.sha256(ARCH.read_bytes()).hexdigest(),modules=M,train_cases=len(configs),finalists=len(rows),rows=rows);(ROOT/'R66_LINEAGE_REBUILD_RESULTS.json').write_text(json.dumps(report,indent=2));print('TOP',[(r['train'][0]['balance'],r['train'][1]['balance'],r['holdout'][0]['balance'],r['holdout'][1]['balance'],r['continuous'][0]['balance'],r['continuous'][1]['balance'],r['continuous'][0]['dd_proxy_pct'],r['continuous'][0]['baskets']) for r in rows[:5]],flush=True)
if __name__=='__main__':main()
