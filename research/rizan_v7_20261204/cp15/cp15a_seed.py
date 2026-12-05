#!/usr/bin/env python3
"""CP15A: EUR-only fixed observable cost screen, no future returns."""
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib,shutil
P=Path(__file__).resolve().parent
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
sha=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
cut=int(pd.Timestamp('2016-01-01',tz='UTC').value//60_000_000_000)
source=P/'november_research/data/corrected/eur_2012_2026.csv'
q=np.fromfile(P/'cp12d/seed/base41232_symbol0.bin',DT)
assert (q['symbol']==0).all() and np.all(np.diff(q['t'])>=0)
cfg=json.loads((P/'cp12d/profile.json').read_text());assert all(m['Sl']==2 for m in cfg[0]['Seed']['Modules'])
# Read only exact entry minutes, independently scan physical prefix with no later rows used.
def scan(rows, stop=None):
    prices={};wanted=set(rows['t'].tolist())
    for chunk in pd.read_csv(source,usecols=['timestamp','open'],chunksize=300000):
        t=pd.to_datetime(chunk.timestamp,utc=True).array.asi8//60_000_000_000
        use=np.isin(t,list(wanted));
        if stop is not None:use &= t<stop
        prices.update(zip(t[use].tolist(),chunk.open.to_numpy()[use].tolist()))
        if stop is not None and t[-1]>=stop:break
    assert set(prices)==wanted,(len(prices),len(wanted))
    o=np.array([prices[int(t)] for t in rows['t']]);side=rows['side'];spread=.00002;slip=.00002;fee=.00006
    entry=o+np.where(side>0,spread,0)+side*slip
    dist=np.maximum.reduce([1.25*rows['atr'],side*(entry-rows['anchor']-np.where(side<0,spread,0)),np.full(len(rows),.00005)])
    ratio=(spread+2*slip+2*fee)/dist
    return rows[np.isfinite(ratio)&(ratio<=.25)],ratio
v,rat=scan(q); pre=q[q['t']<cut]; pv,pr=scan(pre,cut);assert pv.tobytes()==v[v['t']<cut].tobytes()
out=P/'cp15a';seed=out/'seed';seed.mkdir(parents=True,exist_ok=True)
# Preserve original base identifier; only tape rows change.
v.tofile(seed/'base41232_symbol0.bin')
for name in ['base41232_symbol1.bin','gate_D1_756.txt']:shutil.copy2(P/'cp12d/seed'/name,seed/name)
shutil.copy2(P/'cp12d/profile.json',out/'profile.json')
audit=dict(original=len(q),retained=len(v),rejected=len(q)-len(v),prefix_original=len(pre),prefix_retained=len(pv),prefix_exact=True,cutoff='2016-01-01',eur_original_sha256=sha(P/'cp12d/seed/base41232_symbol0.bin'),eur_filtered_sha256=sha(seed/'base41232_symbol0.bin'),xau_unchanged=sha(seed/'base41232_symbol1.bin')==sha(P/'cp12d/seed/base41232_symbol1.bin'),profile_unchanged=sha(out/'profile.json')==sha(P/'cp12d/profile.json'),classification='past-only entry open geometry, historically informed subgroup, prefix scan only; no future outcomes')
(out/'source_audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit,indent=2),flush=True)
