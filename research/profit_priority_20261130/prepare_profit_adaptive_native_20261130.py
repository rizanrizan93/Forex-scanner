"""Materialize prior-only shadow filter for native Phase-A tests. Same causal rule across
A/B and cost scenarios; shadow outcomes reflect that scenario, not future trades.
Not a live shadow engine; filtered tape is an offline research surrogate."""
import json,hashlib
import numpy as np
from regime_expansion import ROOT,DT,START,MID
from profit_priority_screen_20261130 import NV
from profit_adaptive_module_screen_20261130 import LOOKS
R=ROOT;D=R/'profit_adaptive';a=np.load(R/'profit_path_stress/events.npy');scores=np.load(D/'scores.npy');md=json.load(open(R/'profit_priority_pool2/modules.json'))['modules'];r=json.load(open(D/'results.json'));manifest=[]
# Top distinct codes that actually pause modules, not only reweight. Keep the parameter rule fixed.
sel=[];seen=set()
for x in r['chosen']:
 code,k,th,floor,warm,g,f,buf=x['params'];code=int(code)
 if floor!=0 or code in seen:continue
 sel.append(x);seen.add(code)
 if len(sel)==2:break
for sc,(path,cost) in enumerate([('A',1),('A',2),('B',1),('B',2)]):
 profiles=[]
 for j,x in enumerate(sel):
  code,k,th,floor,warm,g,f,buf=x['params'];code=int(code);k=int(k);base=7960+j*4+sc;mods=[];tapes={}
  parts=[]
  for m in range(8):
   risk=(code>>(2*m))&3
   if not risk:continue
   sl,tp,hold=NV[md[m]['vector']];mods.append(dict(Id=m+1,Sl=sl,Tp=tp,Hold=hold,Risk=[0,0,2,3][risk]));ix=(a[:,6]==m)&((scores[k,sc,:,1]<warm)|(scores[k,sc,:,0]>=th));parts.append(a[ix])
  arr=np.concatenate(parts);syms=sorted(set(arr[:,1].astype(int)))
  for sym in syms:
   v=arr[arr[:,1]==sym];v=v[np.lexsort((v[:,6],v[:,0]))];t=np.zeros(len(v),dtype=DT);t['t']=v[:,0];t['symbol']=sym;t['side']=v[:,2];t['atr']=v[:,3];t['anchor']=v[:,4];t['trend']=1+((v[:,6].astype(np.int32)+1)<<8);p=R/'native_seed'/f'base{base}_symbol{sym}.bin';t.tofile(p);tapes[str(sym)]={'rows':len(t),'sha256':hashlib.sha256(t.tobytes()).hexdigest()}
  seed=dict(Base=base,Sl=2,Tp=5,Hold=4,Trend=0,Session=0,Risk=2,Universe=4 if len(syms)==2 else 1 if syms==[0] else 2,Day=2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12,Modules=mods,GuardStart=g,GuardFactor=f,EntrySizingBuffer=buf);profiles.append(dict(Id=f'PROFIT_ADAPTIVE_{7960+j*4}_SC{sc}',Mode='off',Year=2012,EndYear=2018,Seed=seed,GrowthRisk=12,EarlyMask=5,EarlyThreshold=1000));manifest.append(dict(base=base,path=path,cost=cost,code=code,lookback=LOOKS[k],threshold=th,warm=warm,floor=floor,tapes=tapes))
 d=R/'native_runs'/f'profit_adaptive_native_{path.lower()}{cost}';d.mkdir(exist_ok=True);(d/'profiles.json').write_text(json.dumps(profiles,indent=2))
(D/'native_tape_manifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
