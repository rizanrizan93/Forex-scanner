"""Generate original-format 40-byte seed tapes from exact restored CSVs.
2019+ warmup from 2018 as recovered generator; pre-2019 independently extended from full warmup.
Source formulas from recovered_seed_tape_generator.py and freeze extend_seed.py.
"""
from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
from r1_seed_research import build,BASES
from seed_combo import START,MID,END
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'native_seed';OUT.mkdir(exist_ok=True);DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);assert DT.itemsize==40
ALL_BASES=[(tf,fam,lb) for tf in [5,15,60] for fam in range(3) for lb in [8,16,32,64]]
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifest=[]
for sid,name in [(0,'eur_2012_2026.csv'),(1,'xau_2012_2026.csv'),(2,'BTCUSD_M1.csv')]:
 d=pd.read_csv(ROOT/'native_inputs'/name,usecols=['timestamp','open','high','low','close']);d.index=pd.to_datetime(d.pop('timestamp'),utc=True);assert d.index.is_unique and d.index.is_monotonic_increasing
 # archived late generator truncates warmup at 2018-01-01; generate early separately.
 early=d[d.index<pd.Timestamp('2019-01-02',tz='UTC')];late=d[d.index>=pd.Timestamp('2018-01-01',tz='UTC')];earlyraw=build(early,MID) if len(early) else {};lateraw=build(late,END)
 et=early.index.asi8//60_000_000_000;lt=late.index.asi8//60_000_000_000
 for key in BASES:
  base=ALL_BASES.index(key);parts=[]
  for arr,t,onlylate in [(earlyraw.get(key,np.empty((0,5))),et,False),(lateraw[key],lt,True)]:
   idx=arr[:,0].astype(np.int64);times=t[idx];ok=times>=MID if onlylate else times<MID;arr=arr[ok];idx=idx[ok];times=times[ok];b=np.zeros(len(arr),dtype=DT);b['t']=times;b['idx']=idx;b['symbol']=sid;b['side']=arr[:,1];b['trend']=arr[:,4];b['atr']=arr[:,2];b['anchor']=arr[:,3];parts.append(b)
  all=np.concatenate(parts);all.sort(order=['t','symbol']);earlycount=len(parts[0]);latecount=len(parts[1]);p=OUT/f'base{base}_symbol{sid}.bin';all.tofile(p);latepath=OUT/'late';latepath.mkdir(exist_ok=True);parts[1].tofile(latepath/p.name);manifest.append(dict(base=base,symbol=sid,early=earlycount,late=latecount,sha256=digest(p),late_sha256=digest(latepath/p.name)));print('TAPE',sid,base,earlycount,latecount,flush=True)
 del d,early,late,earlyraw,lateraw
(ROOT/'native_seed_manifest.json').write_text(json.dumps(manifest,indent=2));print('SEED COMPLETE',len(manifest),flush=True)
