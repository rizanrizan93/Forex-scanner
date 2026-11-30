"""Retrospective Phase A upgrade only; preserve frozen Phase B profile and handoff gate."""
import json,hashlib,copy,datetime,shutil
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent; original=json.loads((D/'recovered/profiles.json').read_text())[0]
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);cut=int(datetime.datetime(2019,1,1,tzinfo=datetime.timezone.utc).timestamp()/60)
for n in ['early_normal','conf_normal']:
 src=D.parent/'phase3/challengers'/n; q=json.loads((src/'profile.json').read_text())[0]; p=copy.deepcopy(original);p['Id']='INTEGRATE_'+n+'_8962';dest=D/'challengers'/n; (dest/'seed').mkdir(parents=True,exist_ok=True)
 seed=copy.deepcopy(q['Seed']);seed.update(SeedOnly=False,HandoffEquity=original['Seed']['HandoffEquity'],HandoffGate=original['Seed']['HandoffGate']);seed['Modules']+= [dict(m,Id=m['Id']+10000) for m in original['Seed']['Modules']];p['Seed']=seed
 for s in range(2):
  x=np.fromfile(src/'seed'/f'base10512_symbol{s}.bin',DT);y=np.fromfile(D/'recovered/seed'/f'base8962_symbol{s}.bin',DT);assert (x['t']<cut).all();y=y[y['t']>=cut].copy();y['trend']+=10000<<8;out=np.concatenate([x,y]);assert np.all(np.diff(out['t'])>=0);out.tofile(dest/'seed'/f'base10512_symbol{s}.bin');print(n,s,len(x),len(y),len(out))
 shutil.copy2(D/'recovered/seed/gate_D1_756.txt',dest/'seed/gate_D1_756.txt');(dest/'profile.json').write_text(json.dumps([p],indent=2)+'\n');print(n,hashlib.file_digest((dest/'profile.json').open('rb'),'sha256').hexdigest())
 assert all(p[k]==original[k] for k in original if k not in ('Seed','Id'))
