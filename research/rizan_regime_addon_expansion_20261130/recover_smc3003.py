from pathlib import Path
import numpy as np,pandas as pd,hashlib
from r1_seed_research import agg
from smc_session_screen import DT
from seed_combo import START,END
root=Path(__file__).resolve().parent
m=pd.read_csv(root/'native_inputs/xau_2012_2026.csv',usecols=['timestamp','open','high','low','close']);m.index=pd.to_datetime(m.pop('timestamp'),utc=True);t=m.index.asi8//60_000_000_000
h=agg(m,60);a=h.atr;at=h.index+pd.Timedelta(minutes=60);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);common=(h['count'].to_numpy()==60)&(tm>=START)&(tm<END)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<17)&(ix<len(t))&(t[safe]==tm)&np.isfinite(a)&(a>0)&(np.arange(len(h))>=100);trend={}
for tf in [60,240]:
 b=agg(m,tf);direction=np.sign(b.close.ewm(span=20,adjust=False).mean()-b.close.ewm(span=80,adjust=False).mean());b.index+=pd.Timedelta(minutes=tf);i=b.index.get_indexer(at,method='pad');j=np.maximum(i,0);age=(at.asi8-b.index.asi8[j])/60e9;trend[tf]=np.where((i>=0)&(age>=0)&(age<=2*tf)&(b['count'].to_numpy()[j]==tf),direction.to_numpy()[j],0)
vol=a.shift().rolling(60,min_periods=50).median();top=h.high.shift().rolling(32).max();bot=h.low.shift().rolling(32).min();body=h.close-h.open;rows=[]
for side,test in [(1,(h.close>top+.05*a)&(body>.5*a)&(a.shift()<.85*vol)),(-1,(h.close<bot-.05*a)&(body<-.5*a)&(a.shift()<.85*vol))]:
 k=np.flatnonzero(common.to_numpy()&test.to_numpy()&(trend[60]==side));b=np.zeros(len(k),dtype=DT);b['t']=tm[k];b['symbol']=1;b['side']=side;b['atr']=a.to_numpy()[k];b['anchor']=(h.low-.03*a if side==1 else h.high+.03*a).to_numpy()[k];b['trend']=1+2*(trend[60][k]==side)+4*(trend[240][k]==side);rows.append(b)
b=np.concatenate(rows);b.sort(order='t');p=root/'native_seed/base3003_symbol1.bin';b.tofile(p);sha=hashlib.sha256(p.read_bytes()).hexdigest();print(len(b),sha,flush=True);assert sha=='f85d51a3d5a86b0fa731f3d94b28e9f50715c0b9a7863259d2a3afdcc2985a58'
