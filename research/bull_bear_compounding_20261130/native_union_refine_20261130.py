"""Phase-A native-only neighborhood: combine exact selected tapes, not outcome ledgers.
Choices informed by preceding historical results: not a new independent OOS test."""
from pathlib import Path
import numpy as np,json,hashlib
ROOT=Path(__file__).resolve().parent
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
seed=ROOT/'native_seed'; source={b:np.concatenate([np.fromfile(seed/f'base{b}_symbol{s}.bin',dtype=DT) for s in [0,1]]) for b in range(7500,7504)}
# Preserves first-priority existing signal at a shared timestamp, rather than outcome-based choice.
def union(bases):
 a=np.concatenate([source[b] if s==0 else source[b][source[b]['side']==s] for b,s in bases]);a=a[np.argsort(a['t'],kind='stable')];return a[np.r_[True,a['t'][1:]!=a['t'][:-1]]]
variants={7510:[(7500,0),(7502,1)],7511:[(7500,0),(7503,1)],7512:[(7500,0),(7501,-1)],7513:[(7500,0),(7502,1),(7503,1),(7501,-1)]};profiles=[];manifest={}
base=json.loads((ROOT/'native_runs/bull_bear_b1/profiles.json').read_text())[2]
for b,parts in variants.items():
 a=union(parts);manifest[str(b)]={'parents':parts,'rows':len(a),'buy':int((a['side']==1).sum()),'sell':int((a['side']==-1).sum()),'tapes':{}}
 for s in [0,1]:
  f=seed/f'base{b}_symbol{s}.bin';v=a[a['symbol']==s];v.tofile(f);manifest[str(b)]['tapes'][str(s)]={'sha256':hashlib.sha256(v.tobytes()).hexdigest(),'rows':len(v)}
 profiles.append(dict(base,Id=f'UNION_{b}_R4',Seed=dict(base['Seed'],Base=b,Risk=2,Day=2)))
 # 7500 normal improved but DD >50%, compare lower-risk configuration explicitly.
profiles.append(dict(base,Id='REFINE_7500_R4',Seed=dict(base['Seed'],Risk=2,Day=2)))
profiles.append(dict(base,Id='REFINE_7500_T5',Seed=dict(base['Seed'],Tp=4,Hold=3,Risk=3,Day=2)))
for co in [1,2]:
 p=ROOT/'native_runs'/f'bull_bear_refine_b{co}';p.mkdir(exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
(ROOT/'native_union_refine_manifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
