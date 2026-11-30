"""Diagnostic only: explicitly retrospective frozen 2012-18 prefix, causal tail since 2019."""
import json,numpy as np,datetime
from pathlib import Path
D=Path(__file__).resolve().parent; P=D.parent/'phase3/challengers/early_normal';C=D/'challengers/causal32'; O=D/'challengers/hybrid_diagnostic';(O/'seed').mkdir(parents=True,exist_ok=True)
a=json.load(open(P/'profile.json'))[0];b=json.load(open(C/'profile.json'))[0];a['Id']='hybrid_diagnostic';a['EndYear']=2026;a['Seed']['Modules']+= [dict(m,Id=m['Id']+10000) for m in b['Seed']['Modules']];(O/'profile.json').write_text(json.dumps([a]));dt=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);cut=int(datetime.datetime(2019,1,1,tzinfo=datetime.timezone.utc).timestamp()/60)
for s in range(2):
 f=f'base10512_symbol{s}.bin';x=np.fromfile(P/'seed'/f,dt);y=np.fromfile(C/'seed'/f,dt);assert (x['t']<cut).all();y=y[y['t']>=cut].copy();y['trend']+=10000<<8;z=np.concatenate([x,y]);z.tofile(O/'seed'/f);print('hybrid',s,len(x),len(y))
