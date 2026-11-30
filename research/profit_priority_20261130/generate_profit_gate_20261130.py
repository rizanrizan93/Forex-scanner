"""Research-only gate. Each day gets only prior completed UTC D1 bar history; no calendar year trigger."""
from pathlib import Path
import pandas as pd,numpy as np,hashlib,json
R=Path(__file__).resolve().parent
src=R/'native_inputs/xau_2012_2026.csv'
parts=[]
for df in pd.read_csv(src,usecols=['timestamp','high','close'],chunksize=400000):
    day=pd.to_datetime(df.timestamp,utc=True,format='mixed').dt.normalize();df['day']=day
    parts.append(df.groupby('day').agg(high=('high','max'),close=('close','last')))
d=pd.concat(parts).groupby(level=0).agg(high=('high','max'),close=('close','last')).sort_index()
def build(x,look):
    ema60=x.close.ewm(span=60,adjust=False,min_periods=60).mean();ema200=x.close.ewm(span=200,adjust=False,min_periods=200).mean()
    # A high breakout, sustained trend; wait until next UTC day to observe it.
    hit=(x.close>=.99*x.high.shift(1).rolling(look,min_periods=look).max())&(ema60>ema200)&(ema200>ema200.shift(30))
    allowed=(hit.rolling(30,min_periods=1).max()>0)&(x.close>ema200)&(ema60>ema200)
    a=allowed[allowed].index+pd.Timedelta(days=1)
    return a
out={}
for n in (504,756):
 a=build(d,n);p=R/'native_seed'/f'gate_D1_{n}.txt';p.write_text(''.join(f'{t:%Y%m%d}\n' for t in a));
 prefix=d[d.index<pd.Timestamp('2019-01-01',tz='UTC')];assert build(prefix,n).equals(a[a<=pd.Timestamp('2019-01-01',tz='UTC')]);out[str(n)]={'days':len(a),'first':str(a.min()),'pre2019_days':int((a<pd.Timestamp('2019-01-01',tz='UTC')).sum()),'first_after_2014':str(a[a>=pd.Timestamp('2014-01-01',tz='UTC')].min()),'prefix_exact':True,'sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest()}
(R/'profit_gate_manifest.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2),flush=True)
