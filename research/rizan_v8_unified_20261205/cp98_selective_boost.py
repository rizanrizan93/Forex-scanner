"""CP98: preserve CP17B risk reductions and geometry; one-step increase only
on positive conservative incremental paired-cost log growth after 32 observations.
Historical family library remains a limitation. No prospective certification.
Local replay root layout matches CP97 recovery bundle.
"""
import collections,heapq,json,sys,hashlib
from pathlib import Path
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P/'src/research/rizan_v8_unified_20261205'))
from prepare_v9_cp17b import definitions
scope,_,_=definitions();DT=scope['DT'];mods=scope['mods'];shadow=scope['shadow'];encode=scope['encode'];risks=scope['risks'][:4]

def choose(q,d,sid):
 t=d.index.asi8//60_000_000_000;o,h,l=[d[k].to_numpy() for k in ('open','high','low')];sp=d.spread.to_numpy() if sid else np.full(len(d),.00001)
 hist=collections.defaultdict(lambda:collections.deque(maxlen=32));pending=[];z=q.copy();base=q.copy();count=collections.Counter();mature=0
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
  if n==32 and r==orig and r<3:
   w0=1+risks[r]*v;w1=1+risks[r+1]*v
   if np.all(w0>0) and np.all(w1>0):
    a=np.log(w1);delta=a-np.log(w0)
    if np.all(a.mean(axis=0)>0) and np.all(delta.mean(axis=0)-delta.std(axis=0,ddof=1)/np.sqrt(n)>0):r+=1
  z['trend'][i]=(encode(m,r)<<8)|(int(x['trend'])&255)
  count[f'{int(base["trend"][i]>>8)%10}->{r}']+=1
  j=np.searchsorted(t,at);assert j<len(t) and t[j]==at
  c=mods[m];sl=[.35,.75,1.25][c['Sl']];tp=[1.5,2,3,4,5,8][c['Tp']];hold=[30,60,120,240,480][c['Hold']]
  a,r1=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,1);b,r2=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,2)
  heapq.heappush(pending,(max(a,b),i,m,float(r1),float(r2)))
 return z,base,dict(rows=len(q),mature=mature,transitions=dict(count))

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
 src=P/'cp95_shadowgate_physical2020_B1';out=P/'cp98_selective_boost_2020';out.mkdir();seed=out/'seed';seed.mkdir();audit={}
 for sid,name in enumerate(('eur','xau')):
  cols=['timestamp','open','high','low']+(['spread'] if sid else [])
  d=pd.read_csv(src/'inputs'/f'{name}_2012_2026.csv',usecols=cols,parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp')
  assert d.index.is_monotonic_increasing and d.index.is_unique
  q=np.fromfile(P/'source15'/f'source15_symbol{sid}.bin',DT);q=q[q['t']<int(pd.Timestamp('2021-01-01T00:00:00Z').timestamp()/60)]
  z,b,info=choose(q,d,sid);reference=np.fromfile(src/'seed'/f'base40057_symbol{sid}.bin',DT);assert b.tobytes()==reference.tobytes(),name
  cut=pd.Timestamp('2016-01-01T00:00:00Z');pre=q['t']<int(cut.timestamp()/60);zz,bb,_=choose(q[pre],d[d.index<cut],sid);assert zz.tobytes()==z[pre].tobytes()
  assert all(np.array_equal(q[k],z[k]) for k in DT.names if k!='trend');assert np.array_equal(q['trend']&255,z['trend']&255)
  f=seed/f'base40057_symbol{sid}.bin';z.tofile(f);audit[name]={**info,'boosted':int(np.sum(z['trend']!=b['trend'])),'control_exact':True,'prefix_exact':True,'prefix_rows':len(zz),'sha256':sha(f)};print(name,audit[name],flush=True);del d,q,z,b,zz,bb
 cfg=json.loads((src/'profile.json').read_text());cfg[0]['Seed']['Modules']=[dict(m,Id=encode(m['Id'],r),Risk=r) for m in mods.values() for r in range(4)];(out/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n')
 import shutil;shutil.copy2(src/'seed/gate_D1_756.txt',seed/'gate_D1_756.txt');(out/'manifest.json').write_text(json.dumps({'classification':'SELECTIVE_PAIRED_COST_BOOST_DIAGNOSTIC','input_prefix':str(src),'audit':audit,'profile_sha256':sha(out/'profile.json'),'gate_sha256':sha(seed/'gate_D1_756.txt'),'rule':'CP17B unchanged reductions; only one risk index increase after 32 matured samples, paired positive mean log growth and positive incremental mean minus one standard error on both cost legs; no family/geometry changes','limitations':'Historical family prior, modeled M1; not a full prospective market test or risk qualification'},indent=2)+'\n')
if __name__=='__main__':main()
