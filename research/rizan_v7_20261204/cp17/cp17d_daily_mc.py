"""Supplementary calendar-day regime MC; no controller-in-loop claims."""
from pathlib import Path
import sys, json, gzip, hashlib, math
import numpy as np,pandas as pd
from numba import njit
P=Path(__file__).resolve().parent
DAYS=pd.date_range('2012-01-01','2026-11-13',freq='D',tz='UTC');N=len(DAYS)

def regimes():
    parts=[]
    for d in pd.read_csv(P/'november_research/data/corrected/xau_2012_2026.csv',usecols=['timestamp','high','low','close'],chunksize=300000):
        d['day']=d.timestamp.str.slice(0,10);parts.append(d.groupby('day',sort=True).agg(high=('high','max'),low=('low','min'),close=('close','last')))
    d=pd.concat(parts).groupby(level=0,sort=True).agg(high=('high','max'),low=('low','min'),close=('close','last'));d.index=pd.to_datetime(d.index,utc=True)
    tr=pd.concat([d.high-d.low,(d.high-d.close.shift()).abs(),(d.low-d.close.shift()).abs()],axis=1).max(axis=1);atr=tr.ewm(alpha=1/14,adjust=False).mean();st=(d.close.ewm(span=20,adjust=False).mean()-d.close.ewm(span=80,adjust=False).mean())/atr
    base=np.where(st>.7,1,np.where(st<-.7,2,0));flag=(atr>1.7*atr.shift().rolling(60,min_periods=60).median()).to_numpy();r=pd.Series(base+3*flag,index=d.index+pd.Timedelta(days=1));r.iloc[:80]=0
    return r.reindex(DAYS).ffill().fillna(0).to_numpy(dtype=np.int64)

def day_geometry(raw):
    d=json.load(gzip.open(raw,'rt'));eq=d['EquityCurve'];v=np.array([float(x['Equity']) for x in eq]);t=pd.to_datetime([x['At'] for x in eq],utc=True,format='mixed');assert t.is_monotonic_increasing and np.all(v>0)
    days=(t.normalize()-DAYS[0]).days.to_numpy();assert days.min()>=0 and days.max()<N;ret=np.zeros((N,4));prior=100.;start=0
    for i in range(N):
        end=np.searchsorted(days,i,side='right');q=np.r_[prior,v[start:end]]
        if i==N-1:q=np.r_[q,d['Summary']['EndingEquity']]
        x=np.log(q/prior);ret[i]=[x[-1],x.max(),x.min(),np.max(np.maximum.accumulate(x)-x)];prior=q[-1];start=end
    assert abs(prior-d['Summary']['EndingEquity'])<1e-8*prior
    assert abs(ret[:,0].sum()-math.log(prior/100))<1e-9
    return ret

@njit
def calc(ret,starts,block):
    z=np.empty(len(starts));n=len(ret)
    for k in range(len(starts)):
        acc=0.;peak=0.;dd=0.;days=0
        for start in starts[k]:
            for j in range(start,min(start+block,start+n-days)):
                dd=max(dd,peak-(acc+ret[j,2]),ret[j,3]);peak=max(peak,acc+ret[j,1]);acc+=ret[j,0];days+=1
            if days>=n:break
        z[k]=1.-np.exp(-dd)
    return z

def test(raw,reg):
    v=day_geometry(raw);out={};assert len(v)==N
    for block in (20,60):
        starts_by_reg=[np.flatnonzero(reg[:N-block+1]==r) for r in range(6)]
        for mode in (0,1):
            rng=np.random.default_rng(20261205+block+100*mode+2000);m=math.ceil(N/block);starts=rng.integers(0,N-block+1,size=(4000,m));fallback=0
            if mode:
                for j in range(m):
                    s=np.full(4000,reg[0]) if j==0 else np.where(starts[:,j-1]+block<N,reg[np.minimum(starts[:,j-1]+block,N-1)],-1)
                    for r,options in enumerate(starts_by_reg):
                        ix=np.flatnonzero(s==r)
                        if len(options) and len(ix):starts[ix,j]=rng.choice(options,size=len(ix),replace=True)
                        elif len(ix):fallback+=len(ix)
                    fallback+=int(np.sum(s<0))
            vals=calc(v,starts,block);out[f'{block}_{mode}']={'paths':4000,'p95':float(np.quantile(vals,.95)*100),'p99':float(np.quantile(vals,.99)*100),'breach60':int(np.sum(vals>=.6)),'fallback':fallback};print(raw.name,block,mode,out[f'{block}_{mode}'],flush=True)
    return out

if __name__=='__main__':
    reg=regimes();p=Path(sys.argv[1]);raw=next(p.glob('*.json.gz'));res={'raw_sha256':hashlib.file_digest(open(raw,'rb'),'sha256').hexdigest(),'days':N,'regime_counts':np.bincount(reg,minlength=6).tolist(),'blocks':test(raw,reg),'classification':'new supplementary daily block resampling; not actual market replay or exact V6 implementation'};(p/'daily_regime_mc.json').write_text(json.dumps(res,indent=2)+'\n')
