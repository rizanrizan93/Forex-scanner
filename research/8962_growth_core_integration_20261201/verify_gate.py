"""Independent streaming daily reconstruction, exact D1_756 and prefix comparison."""
import csv,hashlib,json
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent
rows={}
with (D/'inputs/xau_2012_2026.csv').open() as f:
 for r in csv.DictReader(f):
  day=r['timestamp'][:10];h=float(r['high']);c=float(r['close']);z=rows.get(day)
  rows[day]=(max(h,z[0]) if z else h,c)
d=pd.DataFrame.from_dict(rows,orient='index',columns=['high','close']);d.index=pd.to_datetime(d.index,utc=True);d=d.sort_index()
def build(x,look=756):
 e60=x.close.ewm(span=60,adjust=False,min_periods=60).mean();e200=x.close.ewm(span=200,adjust=False,min_periods=200).mean()
 hit=(x.close>=.99*x.high.shift(1).rolling(look,min_periods=look).max())&(e60>e200)&(e200>e200.shift(30))
 a=(hit.rolling(30,min_periods=1).max()>0)&(x.close>e200)&(e60>e200)
 return a[a].index+pd.Timedelta(days=1)
a=build(d);data=''.join(f'{t:%Y%m%d}\n' for t in a).encode();assert data==(D/'recovered/seed/gate_D1_756.txt').read_bytes();out={'days':len(a),'first':str(a.min()),'sha256':hashlib.sha256(data).hexdigest(),'prefix_tests':{}}
for year in range(2015,2027):
 cut=pd.Timestamp(f'{year}-01-01',tz='UTC');p=build(d[d.index<cut]);assert p.equals(a[a<=cut]);out['prefix_tests'][str(year)]={'allowed_days':len(p),'identical':True}
(D/'gate_audit.json').write_text(json.dumps(out,indent=2));print(out,flush=True)
