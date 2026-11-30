"""Research-only OHLC screening. Run with exact reconstructed freeze inputs."""
import argparse,csv
from pathlib import Path
import numpy as np,pandas as pd
import numba as nb

@nb.njit
def sim(o,h,l,c,atr,sig,yr,spread,sl,tp,hold):
    out=np.zeros((7,4))
    next_i=1
    for i in range(1,len(o)-1):
        if i<next_i or sig[i-1]==0 or yr[i]<2012 or yr[i]>2018 or not np.isfinite(atr[i-1]) or atr[i-1]<=0:continue
        side=sig[i-1]; a=atr[i-1]*sl; entry=o[i]; cost=spread[i]/a
        end=min(i+hold-1,len(o)-1); r=0.
        while end>i and yr[end]!=yr[i]:end-=1
        for j in range(i,end+1):
            adverse=(entry-l[j] if side==1 else h[j]-entry)/a
            favorable=(h[j]-entry if side==1 else entry-l[j])/a
            if adverse>=1:
                r=min(-1.,side*(o[j]-entry)/a)-cost;end=j;break
            if favorable>=tp:
                r=tp-cost;end=j;break
            if j==end:r=side*(c[j]-entry)/a-cost
        next_i=end+1
        y=yr[i]-2012
        out[y,0]+=1;out[y,1]+=r;out[y,2]+=r>0;out[y,3]+=np.log(max(1e-8,1+.01*r))
    return out

def get_bars(d,tf):
    d=d.set_index('timestamp')
    b=d.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last',**({'spread':'first'} if 'spread' in d else {})})
    b['n']=d.close.resample(f'{tf}min').count()
    return b.dropna()

def feats(b):
    p=b.close.shift()
    atr=pd.concat([b.high-b.low,(b.high-p).abs(),(b.low-p).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean()
    e20=b.close.ewm(span=20,adjust=False).mean();e80=b.close.ewm(span=80,adjust=False).mean()
    strength=(e20-e80)/atr
    vr=atr/atr.shift().rolling(80,min_periods=60).median()
    eff=(b.close-b.close.shift(20)).abs()/b.close.diff().abs().rolling(20).sum()
    return atr,e20,strength,vr,eff

def screen(d,name,cost_mult=1):
    result=[]
    for tf in [15,30,60]:
        b=get_bars(d,tf)
        a,ema,st,vr,eff=feats(b)
        pos=(b.close-b.low)/(b.high-b.low).replace(0,np.nan)
        body=(b.close-b.open)/a
        common=(b.n==tf)&(b.index.to_series().diff().shift(-1)==pd.Timedelta(minutes=tf))&(b.index.hour>=6)&(b.index.hour<19)
        spread=(b.spread.clip(lower=.20)+.08).to_numpy() if name=='xau' else np.full(len(b),.00013)
        spread=spread*cost_mult
        arr=[b[k].to_numpy() for k in ['open','high','low','close']]
        for look in [8,16,32]:
            hi=b.high.shift().rolling(look).max();lo=b.low.shift().rolling(look).min()
            for fam in ['breakout','pullback','sweep','compression']:
                if fam=='pullback' and look!=8:continue
                for regime in [0,1,2]:
                    for side in [1,-1]:
                        if fam=='breakout': test=(b.close>hi if side==1 else b.close<lo)&(side*body>.35)
                        elif fam=='pullback':test=(side*(b.close-ema)>0)&(side*(b.close.shift()-ema.shift())<=0)&(side*body>.20)&(side*st>.4)
                        elif fam=='sweep':test=((b.low<lo)&(b.close>lo) if side==1 else (b.high>hi)&(b.close<hi))&(side*body>.05)
                        else:test=(b.close>hi if side==1 else b.close<lo)&(vr.shift()<.85)&(side*body>.25)
                        gate=[abs(st)<1.2,side*st>.5,vr<1.1][regime]
                        sig=(common&test&gate&((pos>.65) if side==1 else (pos<.35))).to_numpy().astype(np.int8)*side
                        if np.count_nonzero(sig)<35:continue
                        for sl in [1.,1.5,2.]:
                            for tp in [1.5,2.5,4.]:
                                for hold in [8,24,48]:
                                    m=sim(*arr,a.to_numpy(),sig,b.index.year.to_numpy(),spread,sl,tp,hold)
                                    result.append((name,tf,look,fam,regime,side,sl,tp,hold,m))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("inputs",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    ds={}
    for sym in ("eur","xau"):
        ds[sym]=pd.read_csv(args.inputs/f"{sym}_2012_2026.csv")
        ds[sym].timestamp=pd.to_datetime(ds[sym].timestamp,utc=True,format="mixed")
    r1=screen(ds["eur"],"eur")+screen(ds["xau"],"xau")
    r2=screen(ds["eur"],"eur",2)+screen(ds["xau"],"xau",2)
    with args.output.open("w") as f:
        w=csv.writer(f)
        w.writerow(["asset","tf","lookback","family","regime","side","sl_atr","tp_r","hold_bars","cost_mult","year","trades","net_r","wins","log_growth_1pct"])
        for cost,rs in [(1,r1),(2,r2)]:
            for r in rs:
                for y,m in enumerate(r[-1]):
                    w.writerow([*r[:-1],cost,2012+y,*m])
