"""Exhaustive static allocation grid on previously executed B1/B2 basket ledgers.
NOT a price replay. Fixed module selection and deterministic collision priority; no adaptive router.
Risk scales <= 1 preserve the original normalized exposure, not broker lot/margin parity.
"""
import os
os.environ['NUMBA_NUM_THREADS']='2'
os.environ['OPENBLAS_NUM_THREADS']='1'
import json,datetime as dt
from pathlib import Path
import numpy as np
from numba import njit,prange
UTC=dt.timezone.utc
def ts(y):return int(dt.datetime(y,1,1,tzinfo=UTC).timestamp())
START,SPLIT,END=ts(2012),ts(2016),ts(2019)
NAMES=['7200','7201','7202','7300','G25F35']
LEVELS=np.linspace(0.,1.,16)
N=16**5
@njit
def sim(a,jump,weights,begin,end,guard,scale,hard,fee):
 b=100.;pk=100.;dd=0.;n=0;sw=0;prev=-1;last=0.;i=0
 while i<len(a):
  t,x,m,r=a[i];m=int(m)
  if t<begin:i+=1;continue
  if t>=end or b<=0 or (hard and dd>=.55):break
  w=weights[m]
  if w==0:i+=1;continue
  if x>=end:break
  w*=scale if 1-b/pk>=guard else 1.
  if prev>=0 and prev!=m:
   b*=1-fee*w;sw+=1
  prev=m
  b*=1+w*r;pk=max(pk,b);dd=max(dd,1-b/pk);n+=1;last=x
  i=jump[i]
 return b,dd,float(n),float(sw),last
@njit(parallel=True)
def grid(a1,j1,a2,j2):
 out=np.empty((N,10))
 for i in prange(N):
  w=np.empty(5)
  for k in range(5):w[k]=LEVELS[(i>>(4*k))&15]
  x=sim(a1,j1,w,START,SPLIT,.3,.35,True,.0002)
  y=sim(a2,j2,w,START,SPLIT,.3,.35,True,.0002)
  for k in range(5):out[i,k]=x[k];out[i,k+5]=y[k]
 return out
def prepare(events):
 # Fixed, cost-robust priority determined only from completed training outcomes.
 metrics=[]
 for m in NAMES:
  a=[sum(np.log1p(e['Return']) for e in events if e['Module']==m and e['Cost']==co and e['Exit']<SPLIT) for co in (1,2)]
  metrics.append((min(a),m))
 priority={m:i for i,(_,m) in enumerate(sorted(metrics,reverse=True))}
 arrays=[];jumps=[]
 for co in (1,2):
  v=sorted([e for e in events if e['Cost']==co],key=lambda e:(e['Entry'],priority[e['Module']],e['Exit']))
  a=np.array([[e['Entry'],e['Exit'],NAMES.index(e['Module']),e['Return']] for e in v],dtype=np.float64)
  jump=np.maximum(np.arange(len(a))+1,np.searchsorted(a[:,0],a[:,1],side='left'))
  arrays.append(a);jumps.append(jump)
 return arrays,jumps,priority
def weight(i):return np.array([LEVELS[(int(i)>>(4*k))&15] for k in range(5)])
def detail(a,jump,w,begin=START,end=END,guard=.3,scale=.35,hard=True,fee=.0002):
 b=pk=100.;dd=0.;prev=-1;sw=0;n=0;i=0;year=dt.datetime.fromtimestamp(begin,UTC).year;annual={};rets=[];trace=[]
 while i<len(a):
  t,x,m,r=a[i];m=int(m)
  if t<begin:i+=1;continue
  if t>=end or b<=0 or (hard and dd>=.55):break
  if w[m]==0:i+=1;continue
  if x>=end:break
  y=dt.datetime.fromtimestamp(x,UTC).year
  while year<y:annual[str(year)]=b;year+=1
  z=float(w[m])*(scale if 1-b/pk>=guard else 1.)
  if prev>=0 and prev!=m:
   b*=1-fee*z;sw+=1;rets.append(-fee*z)
  prev=m;b*=1+z*r;rets.append(z*r);pk=max(pk,b);dd=max(dd,1-b/pk);n+=1
  trace.append([int(t),int(x),m,z,b]);i=int(jump[i])
 while year<dt.datetime.fromtimestamp(end,UTC).year:annual[str(year)]=b;year+=1
 return dict(balance=b,closed_dd=dd,baskets=n,switches=sw,annual=annual,returns=rets,trace=trace)
def compact(x):return {k:v for k,v in x.items() if k not in ('returns','trace')}
def mc(a):
 z=np.log1p(a);out=[]
 for block in (10,30,60):
  rng=np.random.default_rng(20261130+block);n=len(z);ends=[];dd=[]
  for _ in range(10):
   ix=(rng.integers(0,n,(100,(n+block-1)//block))[:,:,None]+np.arange(block))%n
   v=np.cumsum(z[ix.reshape(100,-1)[:,:n]],axis=1);pk=np.maximum.accumulate(np.maximum(v,0),axis=1)
   ends.extend(100*np.exp(v[:,-1]));dd.extend(1-np.exp((v-pk).min(1)))
  out.append(dict(block=block,paths=1000,p05=float(np.quantile(ends,.05)),p50=float(np.median(ends)),dd_p95=float(np.quantile(dd,.95)),dd_ge60=float(np.mean(np.array(dd)>=.6))))
 return out
def main():
 inp=json.loads(Path('ARCHIVED_BASKET_EVENTS.json').read_text());ev=inp['Events'];assert len(ev)==5021
 a,j,priority=prepare(ev)
 # Validate normalized cash arithmetic for unchanged single-module paths.
 parity={}
 for m,name in enumerate(NAMES):
  w=np.zeros(5);w[m]=1.;p=[]
  for co in range(2):
   x=sim(a[co],j[co],w,START,END,2,1,False,0)
   exp=100*np.prod([1+e['Return'] for e in ev if e['Cost']==co+1 and e['Module']==name])
   assert abs(x[0]-exp)<1e-7,(name,co,x[0],exp)
   p.append([x[0],x[1],int(x[2])])
  parity[name]=p
 # Separate training-only arrays, so ranking cannot consume future outcomes.
 train=[];tj=[]
 for v in a:
  q=v[v[:,0]<SPLIT].copy();train.append(q);tj.append(np.maximum(np.arange(len(q))+1,np.searchsorted(q[:,0],q[:,1],side='left')))
 rows=grid(train[0],tj[0],train[1],tj[1]);np.savez_compressed('STATIC_ALLOCATION_GRID.npz',metrics=rows)
 score=np.minimum(rows[:,0],rows[:,5]);dd=np.maximum(rows[:,1],rows[:,6])
 ok=(score>100)&(dd<=.40)&(np.minimum(rows[:,2],rows[:,7])>=30)
 n=int(ok.sum())
 print('GRID_EXECUTED',N,'eligible',n,flush=True)
 if not n:raise RuntimeError('No eligible training configuration')
 idx=np.lexsort((np.arange(N),dd,-np.where(ok,score,-1)));best=int(idx[0]);w=weight(best)
 full=[detail(a[c],j[c],w) for c in range(2)]
 tr=[detail(train[c],tj[c],w,end=SPLIT) for c in range(2)]
 pre=[detail(a[c],j[c],w,end=SPLIT) for c in range(2)]
 for c in range(2):
  assert tr[c]['trace']==pre[c]['trace'] and tr[c]['balance']==pre[c]['balance']
  assert abs(tr[c]['balance']-rows[best,c*5])<1e-8
  assert abs(full[c]['balance']-sim(a[c],j[c],w,START,END,.3,.35,True,.0002)[0])<1e-8
 report=dict(classification='STATIC_ARCHIVED_SETTLEMENT_PROXY_NOT_NATIVE_PRICE_REPLAY',configurations=N,scenario_evaluations=2*N,training_eligible=n,baskets=len(ev),priority=priority,weights=dict(zip(NAMES,w.tolist())),selected_index=best,training=[compact(x) for x in tr],continuous=[compact(x) for x in full],test_growth=[full[c]['balance']/tr[c]['balance'] for c in range(2)],fixed_parity=parity,prefix_exact=True,mc=[mc(x['returns']) for x in full],top_training=[dict(index=int(i),weights=weight(i).tolist(),metrics=rows[i].tolist()) for i in idx[:20]],limitations=['Archived basket availability and returns depend on prior original wallet and cannot reconstruct missing trades.','No new signal or order replay; no floating equity, lot/margin or market capacity.','Fixed risk weights and training-only priority, no strategy switching engine integration.','Pool and history reused; not independent out-of-sample.'])
 Path('STATIC_ALLOCATION_ACTUAL.json').write_text(json.dumps(report,indent=2)+'\n')
 print('STATIC_ALLOCATION_ACTUAL_SUMMARY '+json.dumps({k:v for k,v in report.items() if k!='top_training'},separators=(',',':')),flush=True)
if __name__=='__main__':main()
