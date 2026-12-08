"""CP103: retain CP17B sizing and geometry; veto only mature negative-edge signals at minimum risk.
Historical family library remains a limitation. No prospective certification.
"""
import collections,heapq,json,sys,hashlib
from pathlib import Path
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent))
from prepare_v9_cp17b import definitions
scope,_,_=definitions();DT=scope['DT'];mods=scope['mods'];shadow=scope['shadow'];encode=scope['encode'];risks=scope['risks'][:4]

def choose(q,d,sid):
 t=d.index.asi8//60_000_000_000;o,h,l=[d[k].to_numpy() for k in ('open','high','low')];sp=d.spread.to_numpy() if sid else np.full(len(d),.00001)
 hist=collections.defaultdict(lambda:collections.deque(maxlen=32));pending=[];z=q.copy();base=q.copy();count=collections.Counter();mature=0;keep=np.ones(len(q),bool)
 for i,x in enumerate(q):
  at=int(x['t']);m=int(x['trend'])>>8;orig=mods[m]['Risk'];r=orig
  while pending and pending[0][0]<at:
   _,_,f,a,b=heapq.heappop(pending);hist[f].append((a,b));mature+=1
  v=np.array(hist[m]);n=len(v)
  if n>=16:
   def score(k):
    w=1+risks[k]*v
    return np.log(w).mean(axis=0).min() if np.all(w>0) else -np.inf
   r=int(np.argmax([score(k) for k in range(orig+1)]))
  base['trend'][i]=(encode(m,r)<<8)|(int(x['trend'])&255)
  if n==32 and r==0:
   w=1+risks[0]*v
   if np.all(w>0):
    a=np.log(w);upper=a.mean(axis=0)+2*a.std(axis=0,ddof=1)/np.sqrt(n)
    if upper[1]<0 and a[:,0].mean()<=0:keep[i]=False
  z['trend'][i]=(encode(m,r)<<8)|(int(x['trend'])&255)
  count[f'{int(base["trend"][i]>>8)%10}->{r}']+=1
  j=np.searchsorted(t,at);assert j<len(t) and t[j]==at
  c=mods[m];sl=[.35,.75,1.25][c['Sl']];tp=[1.5,2,3,4,5,8][c['Tp']];hold=[30,60,120,240,480][c['Hold']]
  a,r1=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,1);b,r2=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,2)
  heapq.heappush(pending,(max(a,b),i,m,float(r1),float(r2)))
 return z[keep],base,dict(rows=len(q),retained=int(keep.sum()),vetoed=int((~keep).sum()),mature=mature,transitions=dict(count))
