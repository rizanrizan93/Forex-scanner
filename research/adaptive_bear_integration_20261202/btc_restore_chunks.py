from pathlib import Path
import pandas as pd, hashlib, sys, json
P=Path(__file__).parent;R=P/'native_inputs';D=P/'btc_parts';D.mkdir(exist_ok=True)
limit=int(sys.argv[1]) if len(sys.argv)>1 else 3
n=0
for i,c in enumerate(pd.read_csv(R/'raw/BTCUSD_M1.csv',chunksize=400000)):
 path=D/f'{i:02}.csv'
 if path.exists():continue
 c.timestamp=c.timestamp+'+00:00'
 p=path.with_suffix('.tmp');c.to_csv(p,index=False,header=i==0);p.rename(path)
 print(i,len(c),path.stat().st_size,flush=True);n+=1
 if n>=limit:break
else:
 ext=pd.read_csv(P/'ext/BTC.csv');ext=ext[ext.timestamp>'2026-10-15 23:59:00+00:00'];path=D/'99.csv';ext.to_csv(path,index=False,header=False);print('ext',len(ext),flush=True)
