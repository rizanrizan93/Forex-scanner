"""Verify the selected native tape against a physically truncated market prefix.
No strategy or position state changed. Compare exact bytes before 2019-01-01.
"""
from pathlib import Path
import numpy as np,pandas as pd,hashlib,json
from r1_seed_research import agg
from smc_session_screen import DT
root=Path(__file__).resolve().parent;cut=pd.Timestamp('2019-01-01',tz='UTC').value//60_000_000_000
m=pd.read_csv(root/'native_phase_a_inputs/xau_2012_2026.csv',usecols=['timestamp','open','high','low','close']);m.index=pd.to_datetime(m.pop('timestamp'),utc=True);t=m.index.asi8//60_000_000_000;start=pd.Timestamp('2012-01-01',tz='UTC').value//60_000_000_000
h=agg(m,60);a=h.atr;at=h.index+pd.Timedelta(minutes=60);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);common=(h['count'].to_numpy()==60)&(tm>=start)&(tm<cut)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<17)&(ix<len(t))&(t[safe]==tm)&np.isfinite(a)&(a>0)&(np.arange(len(h))>=100);trend={}
for tf in [60,240]:
 b=agg(m,tf);dr=np.sign(b.close.ewm(span=20,adjust=False).mean()-b.close.ewm(span=80,adjust=False).mean());b.index+=pd.Timedelta(minutes=tf);i=b.index.get_indexer(at,method='pad');j=np.maximum(i,0);age=(at.asi8-b.index.asi8[j])/60e9;trend[tf]=np.where((i>=0)&(age>=0)&(age<=2*tf)&(b['count'].to_numpy()[j]==tf),dr.to_numpy()[j],0)
vol=a.shift().rolling(60,min_periods=50).median();top=h.high.shift().rolling(16).max();bot=h.low.shift().rolling(16).min();body=h.close-h.open;rows=[]
for side,test in [(1,(h.close>top+.05*a)&(body>.5*a)&(a.shift()<.85*vol)),(-1,(h.close<bot-.05*a)&(body<-.5*a)&(a.shift()<.85*vol))]:
 k=np.flatnonzero(common.to_numpy()&test.to_numpy());b=np.zeros(len(k),dtype=DT);b['t']=tm[k];b['symbol']=1;b['side']=side;b['atr']=a.to_numpy()[k];b['anchor']=(h.low-.03*a if side==1 else h.high+.03*a).to_numpy()[k];b['trend']=1+2*(trend[60][k]==side)+4*(trend[240][k]==side);rows.append(b)
b=np.concatenate(rows);b=b[np.argsort(b['t'],kind='stable')];results=[];parts=[]
for base,mask,side in [(7001,4,0),(7002,2,-1)]:
 x=b[(b['trend']&mask)==mask];x=x[x['side']==side] if side else x;f=root/'native_seed'/f'base{base}_symbol1.bin';full=np.fromfile(f,dtype=DT);prefix=full[full['t']<cut];assert np.array_equal(x,prefix),(base,len(x),len(prefix));parts.append(x);results.append(dict(base=base,prefix_signals=len(x),full_tape_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),prefix_sha256=hashlib.sha256(x.tobytes()).hexdigest(),passed=True))
u=np.concatenate(parts);u=u[np.argsort(u['t'],kind='stable')];u=u[np.r_[True,u['t'][1:]!=u['t'][:-1]]];f=root/'native_seed/base7100_symbol1.bin';full=np.fromfile(f,dtype=DT);assert np.array_equal(full[full['t']<cut],u);results.append(dict(base=7100,prefix_signals=len(u),full_tape_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),prefix_sha256=hashlib.sha256(u.tobytes()).hexdigest(),passed=True));(root/'wide_tape_prefix_audit.json').write_text(json.dumps(dict(method='Bytewise signal tape prefix from physically truncated input; through 2018, features only. Not proof of all execution paths.',results=results),indent=2));print(results)
