"""Extend the already tested H1 compression breakout with completed bars only.
Do not use realized outcomes to generate the tape; preserve Phase-A prefix bytewise."""
from smc_session_screen import build,ROOT,DT
from seed_combo import MID,END
import pandas as pd,numpy as np,json,hashlib
r=next(x for x in json.loads((ROOT/'smc_session_results.json').read_text())['finalists'] if x['base']==2003)
assert r['sym']==1
d=pd.read_csv(ROOT/'native_inputs/xau_2012_2026.csv',usecols=['timestamp','open','high','low','close','spread']);d.index=pd.to_datetime(d.pop('timestamp'),utc=True)
t=d.index.asi8//60_000_000_000
a=build(d,END)[r['tf'],r['family']];tr=r['trend_mask'];a=a[(a[:,4].astype(np.int64)&tr)==tr]
b=np.zeros(len(a),dtype=DT);b['t']=t[a[:,0].astype(np.int64)];b['symbol']=1;b['side']=a[:,1];b['atr']=a[:,2];b['anchor']=a[:,3];b['trend']=a[:,4]
old=np.fromfile(ROOT/'native_seed/base2003_symbol1.bin',dtype=DT);prefix=b[b['t']<MID];assert np.array_equal(old,prefix),(len(old),len(prefix));p=ROOT/'native_seed/base3003_symbol1.bin';b.tofile(p)
meta=dict(base=3003,source_base=2003,tf=r['tf'],family=r['family'],trend_mask=tr,signals=len(b),prefix_exact=len(old),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),handoff=250,selection='Post-hoc handoff after inspecting Phase A. Not independent holdout.')
(ROOT/'extended_smc_seed_manifest.json').write_text(json.dumps(meta,indent=2));print(meta,flush=True)
