import numpy as np,pandas as pd
START=int(pd.Timestamp("2012-01-01",tz="UTC").value//60_000_000_000)
END=int(pd.Timestamp("2019-01-01",tz="UTC").value//60_000_000_000)

def bars(d,tf):
 b=d.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last'});b['n']=d.close.resample(f'{tf}min').count();b=b.dropna();prev=b.close.shift().fillna(b.open);b['atr']=pd.concat([b.high-b.low,(b.high-prev).abs(),(b.low-prev).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();return b

def generate(d,sym,cut):
 t=d.index.asi8//60_000_000_000;daily=d.groupby(d.index.normalize()).agg(high=('high','max'),low=('low','min'),n=('close','size'));daily=daily[daily.n>=600];daily.index+=pd.Timedelta(days=1)
 # Opening range: European morning, closed 06:00-08:00 UTC; no future bars.
 opening=d[(d.index.hour>=6)&(d.index.hour<8)];opening=opening.groupby(opening.index.normalize()).agg(high=('high','max'),low=('low','min'),n=('close','size'));opening=opening[opening.n>=100];opening.index+=pd.Timedelta(hours=8)
 h4=bars(d,240);h4['strength']=(h4.close.ewm(span=20,adjust=False).mean()-h4.close.ewm(span=80,adjust=False).mean())/h4.atr;h4['vr']=h4.atr/h4.atr.shift().rolling(80,min_periods=60).median();h4['eff']=(h4.close-h4.close.shift(20)).abs()/h4.close.diff().abs().rolling(20).sum();h4.index+=pd.Timedelta(hours=4)
 out={}
 for tf in [15,30,60]:
  b=bars(d,tf);at=b.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);j=h4.index.get_indexer(at,method='pad');jj=np.maximum(j,0);age=(at.asi8-h4.index.asi8[jj])/60e9;st=h4.strength.to_numpy()[jj];vr=h4.vr.to_numpy()[jj];ef=h4.eff.to_numpy()[jj];a=b.atr;body=b.close-b.open;cp=(b.close-b.low)/(b.high-b.low).replace(0,np.nan)
  common=(b.n.to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=8)&(at.hour<17)&(ix<len(t))&(t[safe]==tm)&(j>=80)&(age<=480)&(h4.n.to_numpy()[jj]==240)&(a.to_numpy()>0)&np.isfinite(st)&np.isfinite(vr)&np.isfinite(ef)
  for ref,tab in [('OPEN',opening),('PRIOR_DAY',daily)]:
   k=tab.index.get_indexer(at,method='pad');z=np.maximum(k,0);ra=(at.asi8-tab.index.asi8[z])/60e9;valid=(k>=0)&(ra<=(9*60 if ref=='OPEN' else 72*60))
   if ref=='OPEN':valid&=at.normalize()==tab.index[z].normalize()
   high=pd.Series(tab.high.to_numpy()[z],index=b.index);low=pd.Series(tab.low.to_numpy()[z],index=b.index)
   for side in [1,-1]:
    edge=low if side==1 else high;ext=b.low if side==1 else b.high;pos=cp if side==1 else 1-cp
    # First failure: breach reference and close inside; second: previous two bars closed outside and current rejection.
    direct=(side*(ext-edge)<-.04*a)&(side*(b.close-edge)>.04*a)&(side*body>.08*a)&(pos>.65)
    failed=(side*(b.close.shift()-edge)<-.05*a)&(side*(b.close-edge)>.05*a)&(side*body>.35*a)&(pos>.65)
    for fam,test in [('sweep',direct),('failed_break',failed)]:
     for gate,g in [('low_vol_range',(abs(st)<1.2)&(vr<1.0)&(ef<.4)),('range',(abs(st)<1.2)&(vr<1.5)&(ef<.45)),('aligned',(side*st>.5)&(vr<1.5))]:
      q=np.flatnonzero(common&valid&g&test.to_numpy());anc=(b.low-.05*a if side==1 else b.high+.05*a).to_numpy()[q];idx=ix[q];good=side*(d.open.to_numpy()[idx]-anc)>0
      q=q[good];idx=idx[good];anc=anc[good]
      out[(tf,ref,side,fam,gate)]=np.column_stack([t[idx],np.full(len(q),sym),np.full(len(q),side),a.to_numpy()[q],anc,np.ones(len(q)),np.full(len(q),10)])
 return out

def gen(d,other,sym,cut):
 t=d.index.asi8//60_000_000_000;h4=bars(d,240);h4['strength']=(h4.close.ewm(span=20,adjust=False).mean()-h4.close.ewm(span=80,adjust=False).mean())/h4.atr;h4['vr']=h4.atr/h4.atr.shift().rolling(60,min_periods=40).median();h4['eff']=(h4.close-h4.close.shift(20)).abs()/h4.close.diff().abs().rolling(20).sum();h4.index+=pd.Timedelta(hours=4);out={}
 for tf in [15,30,60]:
  b=bars(d,tf);ob=bars(other,tf);at=b.index+pd.Timedelta(minutes=tf);ob.index+=pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);j=h4.index.get_indexer(at,method='pad');jj=np.maximum(j,0);age=(at.asi8-h4.index.asi8[jj])/60e9;st=h4.strength.to_numpy()[jj];vr=h4.vr.to_numpy()[jj];ef=h4.eff.to_numpy()[jj];atr=b.atr;body=b.close-b.open;cp=(b.close-b.low)/(b.high-b.low).replace(0,np.nan)
  # exact aligned completed bars, no forward fill of peer closes; no missing peer bar entry
  peer=ob.close.reindex(at);peer.index=b.index;pn=ob.n.reindex(at);pn.index=b.index
  ownret=np.log(b.close/b.close.shift(8));peerret=np.log(peer/peer.shift(8));osd=ownret.shift().rolling(80,min_periods=60).std();psd=peerret.shift().rolling(80,min_periods=60).std();z=ownret/osd-peerret/psd;corr=ownret.shift().rolling(80,min_periods=60).corr(peerret.shift());ema=b.close.ewm(span=20,adjust=False).mean();rng=(b.high-b.low)/atr;hi=b.high.shift().rolling(12).max();lo=b.low.shift().rolling(12).min();common=(b.n.to_numpy()==tf)&(pn.to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<17)&(ix<len(t))&(t[safe]==tm)&(j>=80)&(age<=480)&(h4.n.to_numpy()[jj]==240)&(atr.to_numpy()>0)&np.isfinite(st)&np.isfinite(vr)&np.isfinite(ef)&np.isfinite(z)&(corr.to_numpy()>.2)
  for side in [1,-1]:
   pos=cp if side==1 else 1-cp;edge=lo if side==1 else hi;ext=b.low if side==1 else b.high;wick=(side*(ext-edge)<0)&(side*(b.close-edge)>0)&(pos>.65)&(side*body>0);reclaim=(side*(b.close-ema)>0)&(side*(b.close.shift()-ema.shift())<0)&(pos>.65)&(side*body>.15*atr);div=(side*z<-1.0)&(side*peerret>0);mom=(side*z>.6)&(side*peerret>0)&(side*ownret>0)
   for fam,test in [('relative_sweep',wick&div),('relative_reclaim',reclaim&div),('peer_follow',reclaim&mom),('peer_impulse',(side*body>.65*atr)&(pos>.75)&mom)]:
    for gate,g in [('range',(abs(st)<1.2)&(vr<1.3)&(ef<.45)),('aligned',(side*st>.5)&(vr<1.7)),('lowvol',(vr<1.)&(abs(st)<2))]:
     q=np.flatnonzero(common&g&test.to_numpy());anchor=(b.low-.05*atr if side==1 else b.high+.05*atr).to_numpy()[q];idx=ix[q];valid=side*(d.open.to_numpy()[idx]-anchor)>0;q=q[valid];idx=idx[valid];anchor=anchor[valid];out[(tf,side,fam,gate)]=np.column_stack([t[idx],np.full(len(q),sym),np.full(len(q),side),atr.to_numpy()[q],anchor,np.ones(len(q)),np.full(len(q),12)])
 return out
