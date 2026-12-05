#!/usr/bin/env python3
"""Fixed raw H4 bear breakout and H1 range sweep, paired M1 shadow only."""
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib
from numba import njit
P=Path(__file__).resolve().parent
START=pd.Timestamp('2012-01-01',tz='UTC'); SPLIT=pd.Timestamp('2016-01-01',tz='UTC'); END=pd.Timestamp('2019-01-01',tz='UTC')
s=(P/'cp12a_seed.py').read_text();block=s[s.index('@njit(cache=True)\ndef shadow('):s.index('\ndef select(')].replace('@njit(cache=True)','@njit(cache=False)');exec(compile(block,'cp12a_seed.py','exec'))
def signals(d):
    parts=[]
    for minutes in (240,60):
        b=d.resample(f'{minutes}min',closed='left',label='right').agg({'open':'first','high':'max','low':'min','close':'last'});count=d.close.resample(f'{minutes}min',closed='left',label='right').count();b=b[count==minutes].copy()
        o,h,l,c=[b[k] for k in ('open','high','low','close')];atr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1).rolling(14,min_periods=14).mean();fast=c.ewm(span=20,adjust=False,min_periods=80).mean();slow=c.ewm(span=80,adjust=False,min_periods=80).mean();eligible=(b.index>=START)&(b.index.hour>=7)&(b.index.hour<17)&(b.index.dayofweek<5)&(atr>0)&fast.notna()
        lo=l.shift(1).rolling(16 if minutes==240 else 12).min();hi=h.shift(1).rolling(12).max()
        if minutes==240: defs=[('H4_BEAR',-1,(fast<slow)&(c<lo),c+.35*atr)]
        else:
            rg=(fast-slow).abs()<=atr;defs=[('H1_RANGE',1,rg&(l<lo)&(c>lo)&(c>o),l-.1*atr),('H1_RANGE',-1,rg&(h>hi)&(c<hi)&(c<o),h+.1*atr)]
        for family,side,cond,anchor in defs:
            ix=b.index[eligible&cond];k=d.index.get_indexer(ix);valid=k>=0;ix=ix[valid];k=k[valid];a=atr.loc[ix].to_numpy();anc=anchor.loc[ix].to_numpy();valid=side*(d.open.to_numpy()[k]-anc)>0
            parts.extend((int(t.value//60_000_000_000),family,side,float(ar),float(an)) for t,ar,an in zip(ix[valid],a[valid],anc[valid]))
    return sorted(parts)
def calc(rows):
    result={}
    for sym in ('EURUSD','XAUUSD'):
        for fam in ('H4_BEAR','H1_RANGE'):
            group={};qual=True
            for label,late in [('2012_2015',False),('2016_2018',True)]:
                a=[r for r in rows if r['symbol']==sym and r['family']==fam and (r['t']>=SPLIT.value//60_000_000_000)==late and not r['censored']];v=np.array([[r['r1'],r['r2']] for r in a]);n=len(a);means=v.mean(axis=0).tolist() if n else [None,None];group[label]={'n':n,'mean_r1':means[0],'mean_r2':means[1]};qual=qual and n>=30 and means[0]>0 and means[1]>0
            result[sym+'|'+fam]={'periods':group,'screen_pass':bool(qual)}
    return result
rows=[];prefix={}
for sid,sym,name in [(0,'EURUSD','eur'),(1,'XAUUSD','xau')]:
    cols=['timestamp','open','high','low','close']+(['spread'] if sid else []);parts=[]
    for x in pd.read_csv(P/f'november_research/data/corrected/{name}_2012_2026.csv',usecols=cols,chunksize=400000):
        x['timestamp']=pd.to_datetime(x.timestamp,utc=True);parts.append(x[x.timestamp<END]);
        if x.timestamp.iloc[-1]>=END:break
    d=pd.concat(parts,ignore_index=True).set_index('timestamp');del parts;assert d.index.is_monotonic_increasing and d.index.is_unique
    full=signals(d);pre=signals(d[d.index<SPLIT].copy());assert pre==[r for r in full if r[0]<SPLIT.value//60_000_000_000];prefix[sym]={'exact':True,'n':len(pre),'full':len(full)}
    t=d.index.asi8//60_000_000_000;o,h,l=[d[k].to_numpy() for k in ('open','high','low')];sp=d.spread.to_numpy() if sid else np.full(len(d),.00001)
    for at,fam,side,atr,anchor in full:
        i=np.searchsorted(t,at);assert i<len(t) and t[i]==at
        a,r=shadow(t,o,h,l,sp,i,side,atr,anchor,sid,1.25,5.,480,1);b,u=shadow(t,o,h,l,sp,i,side,atr,anchor,sid,1.25,5.,480,2)
        rows.append(dict(t=at,symbol=sym,family=fam,side=side,atr=atr,anchor=anchor,r1=float(r),r2=float(u),censored=bool(max(a,b)==9223372036854775807)))
    print(sym,len(full),len(pre),flush=True);del d,t,o,h,l,sp
result={'status':'actual paired M1 shadow, no wallet sizing','prereg':'69bec7123119e3fefb40fb35e33bbe6a99d5d23c','signals':len(rows),'cost_evaluations':2*len(rows),'censored':sum(r['censored'] for r in rows),'prefix':prefix,'families':calc(rows)}
(P/'CP15B_SHADOW_ROWS.json').write_text(json.dumps(rows,separators=(',',':'))+'\n');(P/'CP15B_SHADOW.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2),flush=True)
