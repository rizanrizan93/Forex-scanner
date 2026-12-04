"""Preserve SOURCE15 opportunities, adapt contracts using strictly matured paired differences.
Historical contract library, not independent OOS. All records retained, no archived membership.
"""
import json, hashlib, collections, heapq, math, sys, gc, shutil
from pathlib import Path
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent; sys.path.insert(0,str(ROOT/'cp57/dependencies'))
from cp42_seed import simulate,DT
MID=int(pd.Timestamp('2019-01-01',tz='UTC').value//60_000_000_000); END=int(pd.Timestamp('2026-11-13T03:00:00Z').value//60_000_000_000)
STOPS=[.35,.75,1.25];TPS=[1.5,2.,3.,4.,5.,8.];HOLD=[30,60,120,240,480];RISKS=[.02,.03,.04,.05,.06,.08]
BASE=ROOT/'cp57/profiles/SOURCE15'; profile=json.loads((BASE/'frozen_profile.json').read_text()); bases={m['Id']:m for m in profile[0]['Seed']['Modules']}; by=collections.defaultdict(list); mods={}
for m in json.loads((ROOT/'cp57/module_registry44.json').read_text())['modules']:
 c=dict(m['contract']);c['Id']=100+c['Id'];mods[c['Id']]=c;by[m['symbol'],m['family']].append(c)
for k,v in by.items():v.sort(key=lambda x:x['Id'])
def load(path,sid):
 cols=['timestamp','open','high','low']+(['spread'] if sid else []);chunks=[[],[],[],[],[]]
 for d in pd.read_csv(path,usecols=cols,chunksize=150000):
  vals=[pd.to_datetime(d.timestamp.str[:19],format='%Y-%m-%d %H:%M:%S',utc=True).array.asi8//60_000_000_000,d.open.to_numpy(),d.high.to_numpy(),d.low.to_numpy(),np.maximum(d.spread.to_numpy(),0) if sid else np.full(len(d),.00001)]
  for a,b in zip(chunks,vals):a.append(b)
 a=tuple(np.concatenate(x) for x in chunks);assert np.all(np.diff(a[0])>0);return a

def select(data,sid,cut):
 t,o,h,l,sp=data;raw=np.fromfile(BASE/'seed'/f'base40057_symbol{sid}.bin',DT);raw=raw[raw['t']<cut];ix=np.searchsorted(t,raw['t']);assert np.array_equal(t[ix],raw['t']);assert np.all(np.diff(raw['t'])>=0)
 hist=collections.defaultdict(lambda:collections.deque(maxlen=32));pending=[];seq=0;switches=collections.Counter();shadows=0;out=raw.copy();choices=[]
 def evalc(z,i,c):
  nonlocal shadows
  vals=[simulate(t,o,h,l,sp,i,int(z['side']),float(z['atr']),float(z['anchor']),sid,STOPS[c['Sl']],TPS[c['Tp']],HOLD[c['Hold']],cost) for cost in (1,2)];shadows+=2
  return max(int(v[0]) for v in vals),np.array([math.log(max(.05,1+RISKS[c['Risk']]*float(v[1]))) for v in vals])
 for j,z in enumerate(raw):
  at=int(z['t']);fam=int(z['trend'])>>8;side=int(z['side']);base=bases[fam];vs=by[sid,fam]
  while pending and pending[0][0]<at:
   av,_,key,diff=heapq.heappop(pending);hist[key].append(diff)
  best=None
  for c in vs:
   key=(fam,side,c['Id']);a=np.asarray(hist[key]);n=len(a)
   if n<24:continue
   score=a.mean(axis=0)-a.std(axis=0,ddof=1)/math.sqrt(n)
   # Both modeled costs must show positive incremental log growth; no absolute-edge veto.
   if np.min(score)>0:
    rank=(float(np.min(score)),-c['Id'])
    if best is None or rank>best[0]:best=(rank,c,n)
  if best is not None:
   rank,c,n=best;out[j]['trend']=1+(c['Id']<<8);switches[str(c['Id'])]+=1;choices.append([at,sid,fam,side,c['Id'],rank[0],n])
  ba,bv=evalc(z,ix[j],base)
  for c in vs:
   av,v=evalc(z,ix[j],c);heapq.heappush(pending,(max(ba,av),seq,(fam,side,c['Id']),v-bv));seq+=1
 return out,choices,dict(raw=len(raw),shadow_cost_evals=shadows,switches=len(choices),by_contract=dict(switches))

if __name__=='__main__':
 P=ROOT/'profiles/INCREMENTAL';(P/'seed').mkdir(parents=True,exist_ok=True);aud={};allchoices=[]
 for sid,name in enumerate(['eur','xau']):
  full=load(ROOT/'inputs'/f'{name}_2012_2026.csv',sid);rows,c,a=select(full,sid,END);del full;gc.collect();print(name,a,flush=True)
  pre=load(Path('/mnt/data/cp46')/f'{name}_physical2019.csv',sid);assert pre[0][-1]<MID;p,pc,b=select(pre,sid,MID);del pre;gc.collect();assert rows[rows['t']<MID].tobytes()==p.tobytes();assert [x for x in c if x[0]<MID]==pc;print('PREFIX PASS',name,b,flush=True)
  path=P/'seed'/f'base40059_symbol{sid}.bin';rows.tofile(path);aud[name]={'full':a,'prefix':b,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'physical_prefix_exact':True};allchoices.extend(c)
 profile[0]['Seed']['Base']=40059;profile[0]['Seed']['Modules']+=list(mods.values());profile[0]['Id']='V6_CP58_INCREMENTAL';(P/'frozen_profile.json').write_text(json.dumps(profile,indent=2)+'\n');shutil.copy2(BASE/'seed/gate_D1_756.txt',P/'seed/gate_D1_756.txt');(ROOT/'selector_audit.json').write_text(json.dumps(aud,indent=2)+'\n');(ROOT/'choices.json').write_text(json.dumps(allchoices)+'\n');print('DONE',flush=True)
