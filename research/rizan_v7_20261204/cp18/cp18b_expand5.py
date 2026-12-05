#!/usr/bin/env python3
"""Paired-cost matured shadow risk selection; no additional signal veto."""
from pathlib import Path
import collections, heapq, hashlib, json, shutil
import numpy as np,pandas as pd
from numba import njit
P=Path(__file__).resolve().parent
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);assert DT.itemsize==40
s=(P/'cp12a_seed.py').read_text();block=s[s.index('@njit(cache=True)\ndef shadow('):s.index('\ndef select(')].replace('@njit(cache=True)','@njit(cache=False)');exec(compile(block,'cp12a_seed.py','exec'))
cut=int(pd.Timestamp('2016-01-01',tz='UTC').value//60_000_000_000)
cfg=json.loads((P/'source15/profile.json').read_text());mods={m['Id']:m for m in cfg[0]['Seed']['Modules']};risks=np.array([.02,.03,.04,.05,.06,.08]);
sha=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
def encode(m,r):return 1000+10*m+r

def choose(q,d,sid):
 t=d.index.asi8//60_000_000_000; o,h,l=[d[k].to_numpy() for k in ('open','high','low')];sp=d.spread.to_numpy() if sid else np.full(len(d),.00001)
 hist=collections.defaultdict(lambda:collections.deque(maxlen=32)); pending=[]; z=q.copy(); matured=0; changed=0; expanded=0; counts=collections.Counter(); transitions=collections.Counter(); decisions=[]
 for i,x in enumerate(q):
  at=int(x['t']);m=int(x['trend'])>>8;original=mods[m]['Risk'];risk=original
  while pending and pending[0][0]<at:
   _,_,f,r1,r2=heapq.heappop(pending);hist[f].append((r1,r2));matured+=1
  v=np.array(hist[m]); n=len(v)
  if n>=16:
   scores=[]
   for r in range(original+1):
    w=1+risks[r]*v
    score=float(np.log(w).mean(axis=0).min()) if np.all(w>0) else -np.inf
    scores.append(score)
   risk=int(np.argmax(scores));changed+=risk!=original
   if n==32:
    old=1+risks[risk]*v; candidates=[]
    if np.all(old>0):
     for r in range(risk+1,4):
      w=1+risks[r]*v
      if not np.all(w>0):continue
      delta=np.log(w)-np.log(old)
      bound=float((delta.mean(axis=0)-1.645*delta.std(axis=0,ddof=1)/np.sqrt(n)).min())
      if bound>0:candidates.append((bound,-r))
    if candidates:risk=-max(candidates)[1];expanded+=1
  counts[f'{m}:{risk}']+=1; transitions[f'{original}->{risk}']+=1
  z['trend'][i]=(encode(m,risk)<<8)|(int(x['trend'])&255)
  j=np.searchsorted(t,at);assert j<len(t) and t[j]==at
  c=mods[m];sl=[.35,.75,1.25][c['Sl']];tp=[1.5,2,3,4,5,8][c['Tp']];hold=[30,60,120,240,480][c['Hold']]
  a,r1=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,1);b,r2=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,2)
  heapq.heappush(pending,(max(a,b),i,m,float(r1),float(r2)))
 return z,dict(signals=len(q),incumbent_reduced=int(changed),expanded=expanded,matured=matured,counts=dict(counts),transitions=dict(transitions))

out=P/'cp18/EXPAND5';seed=out/'seed';seed.mkdir(parents=True,exist_ok=True);audit={}
for sid,name in [(0,'eur'),(1,'xau')]:
 cols=['timestamp','open','high','low']+(['spread'] if sid else []);d=pd.read_csv(P/f'prefix2019/{name}_2012_2026.csv',usecols=cols,parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp');assert d.index.is_monotonic_increasing and d.index.is_unique
 q=np.fromfile(P/'cp18/FIXED/seed'/f'base40057_symbol{sid}.bin',DT);z,a=choose(q,d,sid);v,pre=choose(q[q['t']<cut],d[d.index<pd.Timestamp('2016-01-01',tz='UTC')].copy(),sid);assert v.tobytes()==z[z['t']<cut].tobytes()
 assert all(np.array_equal(q[k],z[k]) for k in DT.names if k!='trend');assert np.array_equal(q['trend']&255,z['trend']&255)
 path=seed/f'base40057_symbol{sid}.bin';z.tofile(path);audit[name]={**a,'prefix_exact':True,'prefix_count':len(v),'sha256':sha(path)};print(name,audit[name],flush=True);del d,q,z,v
cfg[0]['EndYear']=2018;cfg[0]['Seed'].update(SeedOnly=True,HandoffEquity=1e12);cfg[0]['Seed']['Modules']=[dict(m,Id=encode(m['Id'],r),Risk=r) for m in mods.values() for r in range(4)]
(out/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n');shutil.copy2(P/'source15/seed/gate_D1_756.txt',seed/'gate_D1_756.txt');(out/'source_audit.json').write_text(json.dumps(audit,indent=2)+'\n');print('PASS',flush=True)
