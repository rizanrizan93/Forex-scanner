from pathlib import Path
import os
import numpy as np
import pandas as pd

root = Path(os.environ.get('RIZAN_RESTORED_WORK','/workspace/scratch/5cedb7096ebe'))
source = root / 'replay_recovery/inputs/eur_2012_2026.csv'
existing = root / 'research10b/data/base3_symbol0.bin'
out = Path(__file__).parent / 'seed'
out.mkdir(exist_ok=True)
cols = ['timestamp', 'open', 'high', 'low', 'close']
early = []
for part in pd.read_csv(source, usecols=cols, chunksize=400000):
    early.append(part[part.timestamp < '2019-01-02'])
    if part.timestamp.iloc[-1] >= '2019-01-02':
        break
m = pd.concat(early, ignore_index=True)
m.index = pd.to_datetime(m.pop('timestamp'), utc=True)
assert m.index.is_monotonic_increasing and m.index.is_unique
def bars(tf):
    group = m.resample(f'{tf}min')
    h = group.agg(dict(open='first', high='max', low='min', close='last'))
    h['count'] = group.close.count()
    return h.dropna()
h=bars(5)
at=h.index+pd.Timedelta(minutes=5)
prev=h.close.shift().fillna(h.open)
atr=pd.concat([h.high-h.low,(h.high-prev).abs(),(h.low-prev).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean()
mins=at.asi8//60_000_000_000
idx=m.index.get_indexer(at)
eligible=(idx>=0)&(h['count']==5)&(at.year>=2012)&(at.year<2019)&(at.dayofweek<5)&(at.hour<20)&(atr>0)&(np.arange(len(h))>=256)
trend={}
for tf in (60,240):
    higher=bars(tf)
    direction=np.sign(higher.close.ewm(span=20,adjust=False).mean()-higher.close.ewm(span=80,adjust=False).mean()).to_numpy()
    end=higher.index+pd.Timedelta(minutes=tf)
    ix=end.get_indexer(at, method='pad')
    safe=np.maximum(ix,0)
    age=(at.asi8-end.asi8[safe])/60e9
    trend[tf]=np.where((ix>=0)&(age<=2*tf)&(higher['count'].to_numpy()[safe]==tf),direction[safe],0)
dtype=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
arrays=[]
for side, select, anchor in (
    (1,(h.close>h.high.shift().rolling(64).max()+.05*atr)&(h.close>h.open),h.low-.05*atr),
    (-1,(h.close<h.low.shift().rolling(64).min()-.05*atr)&(h.close<h.open),h.high+.05*atr)):
    j=np.flatnonzero(eligible&select)
    rows=np.zeros(len(j),dtype=dtype)
    for name,value in dict(t=mins[j],idx=idx[j],side=side,trend=1+2*(trend[60][j]==side)+4*(trend[240][j]==side),atr=atr.to_numpy()[j],anchor=anchor.to_numpy()[j]).items():
        rows[name]=value
    arrays.append(rows)
early=np.concatenate(arrays)
early.sort(order='t')
late=np.fromfile(existing,dtype=dtype)
assert early['t'][-1]<late['t'][0]
np.concatenate([early,late]).tofile(out/'base3_symbol0.bin')
print('causal seed rows',len(early),len(late))
