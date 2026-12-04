"""CP57 reconstructed SELL family from closed-bar source.
Inputs are exact private canonical XAU M1 CSV. No archived admissions used.
Two-sided 7201 parent is not an exact reconstruction; the SELL subset matches
all 272 records of archived base8400 family 1 byte-for-byte before 2019.
"""
from pathlib import Path
import argparse,hashlib,json
import numpy as np,pandas as pd

DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
START=int(pd.Timestamp('2012-01-01',tz='UTC').value//60_000_000_000)
MID=int(pd.Timestamp('2019-01-01',tz='UTC').value//60_000_000_000)
END=int(pd.Timestamp('2026-11-13T03:00:00Z').value//60_000_000_000)
def load(path):
 d=pd.read_csv(path,usecols=['timestamp','open','high','low','close','spread']);d.index=pd.to_datetime(d.pop('timestamp').str[:19],format='%Y-%m-%d %H:%M:%S',utc=True);assert d.index.is_unique and d.index.is_monotonic_increasing;return d
def agg(m,tf):
 g=m.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last'});g['count']=m.close.resample(f'{tf}min').count();g=g.dropna();pc=g.close.shift().fillna(g.open);g['atr']=pd.concat([g.high-g.low,(g.high-pc).abs(),(g.low-pc).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();return g
def generate(d,cut):
 t=d.index.asi8//60_000_000_000;ht={}
 for tf in [60,240]:
  b=agg(d,tf);b['trend']=np.sign(b.close.ewm(span=20,adjust=False).mean()-b.close.ewm(span=80,adjust=False).mean());b.index+=pd.Timedelta(minutes=tf);ht[tf]=b[['trend','count']]
 parts=[]
 for tf,look,comp,lim in [(60,16,.85,.5),(30,8,.65,.65)]:
  h=agg(d,tf);a=h.atr;at=h.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);common=(h['count'].to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<17)&(ix<len(t))&(t[safe]==tm)&np.isfinite(a)&(a>0)&(np.arange(len(h))>=100);trend={}
  for q in [60,240]:
   b=ht[q];j=b.index.get_indexer(at,method='pad');k=np.maximum(j,0);age=(at.asi8-b.index.asi8[k])/60e9;trend[q]=np.where((j>=0)&(age>=0)&(age<=2*q)&(b['count'].to_numpy()[k]==q),b.trend.to_numpy()[k],0)
  body=h.close-h.open;vol=a.shift().rolling(60,min_periods=50).median();top=h.high.shift().rolling(look).max();bot=h.low.shift().rolling(look).min()
  pp=[]
  for side,test in [(1,(h.close>top+.05*a)&(body>lim*a)&(a.shift()<comp*vol)),(-1,(h.close<bot-.05*a)&(body<-lim*a)&(a.shift()<comp*vol))]:
   eligible=((trend[60]==side)|(trend[240]==side)) if tf==60 else (trend[240]==side)
   q=np.flatnonzero(common&test.to_numpy()&eligible);r=np.zeros(len(q),DT);r['t']=tm[q];r['symbol']=1;r['side']=side;r['trend']=1+2*(trend[60][q]==side)+4*(trend[240][q]==side);r['atr']=a.to_numpy()[q];r['anchor']=(h.low-.03*a if side==1 else h.high+.03*a).to_numpy()[q];pp.append(r)
  pp=np.concatenate(pp);pp=pp[np.argsort(pp['t'],kind='stable')];parts.append(pp)
 q=np.concatenate(parts);q=q[np.argsort(q['t'],kind='stable')];q=q[np.r_[True,q['t'][1:]!=q['t'][:-1]]]
 s=q[q['side']==-1].copy();s['trend']=257
 return s
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('full',type=Path);p.add_argument('physical_prefix',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 sha=lambda x:hashlib.sha256(x).hexdigest()
 d=load(a.physical_prefix);assert d.index.max()<pd.Timestamp('2019-01-01',tz='UTC');pre=generate(d,MID);del d
 assert len(pre)==272 and sha(pre.tobytes())=='783ed6416fed383e7ee19b6beca1798fb8a3a075e27fe56479cfc1650674b796'
 full=generate(load(a.full),END);assert full[full['t']<MID].tobytes()==pre.tobytes();assert len(full)==456 and sha(full.tobytes())=='112e604c784d200870eabb79b9b17c6251c91666dd7dff8118d38a12d3f3de24'
 pre.tofile(a.out/'module1_prefix.bin');full.tofile(a.out/'module1_full.bin');print('PASS CP57 SELL family exact and physical prefix',len(pre),len(full),sha(full.tobytes()))
