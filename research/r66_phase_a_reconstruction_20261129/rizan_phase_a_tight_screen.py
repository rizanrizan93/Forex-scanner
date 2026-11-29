import numpy as np,pandas as pd,zipfile,json,hashlib,math,itertools
from pathlib import Path
from numba import njit
ROOT=Path('/mnt/data'); ARCH=ROOT/'rizan_inputs/RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip'
# Independent M1 screening, not NovemberReplay parity. Archive's original time labels used.
@njit
def outcomes(idx,side,atr,sl,tp,hold,t,o,h,l,c,cost):
 n=len(idx); ends=np.empty(n,np.int64); pnl=np.empty(n); low=np.empty(n); high=np.empty(n); stop=np.empty(n)
 for k in range(n):
  i=idx[k]; d=side[k]; p=o[i]; s=atr[k]*sl; q=atr[k]*tp; ct=cost[i]; stop[k]=s+ct
  mn=0.;mx=0.;ex=p; j=i
  while j<len(t) and t[j]<t[i]+hold:
   # pessimistic stop-first when both hit; gap fills at open
   a=d*(o[j]-p); adverse=(l[j]-p if d==1 else p-h[j]); favorable=(h[j]-p if d==1 else p-l[j]);
   if a<=-s: ex=o[j];mn=min(mn,a);break
   if a>=q: ex=p+d*q;mx=max(mx,q);break
   if adverse<=-s: ex=p-d*s;mn=min(mn,-s);break
   if favorable>=q: ex=p+d*q;mn=min(mn,adverse);mx=max(mx,q);break
   mn=min(mn,adverse);mx=max(mx,favorable);ex=c[j]
   if j+1==len(t) or t[j+1]>=t[i]+hold:break
   j+=1
  ends[k]=t[j];pnl[k]=d*(ex-p)-ct;low[k]=min(mn,d*(ex-p))-ct;high[k]=max(mx,d*(ex-p))-ct
 return ends,pnl,low,high,stop
@njit
def wallet(a,risk,begin,end):
 # columns: entry,exit,pnl,min,max,stop,price,lotstep,month,symbol
 bal=100.;peak=100.;dd=0.;busy=-1.;cnt=0;wins=0;gross=0.;loss=0.;skip=0; maxmargin=0.; yr=np.zeros(7); yr[:]=np.nan
 for row in a:
  t,e,p,lo,hi,st,price,step,month,sym=row
  if t<begin or e>=end:continue
  if t<=busy:continue
  if st<=0 or price<=0:continue
  qty=np.floor(min(bal*risk/st,bal*100/price)/step)*step
  if qty<step:skip+=1;continue
  # conservative within-basket ordering of extrema; upper bound on DD, not tick DD
  peak=max(peak,bal+qty*hi);dd=max(dd,1-(bal+qty*lo)/peak);maxmargin=max(maxmargin,qty*price/(200*bal))
  v=qty*p;bal+=v;peak=max(peak,bal);busy=e;cnt+=1;wins+=v>0;gross+=max(v,0);loss+=max(-v,0);yr[int(month)//12]=bal
  if bal<=0:break
 return bal,dd,cnt,wins,gross,loss,skip,maxmargin,yr

def read(sym):
 name='eur' if sym==0 else 'xau';chunks=[];z=zipfile.ZipFile(ARCH)
 with z.open('inputs/'+name+'_2012_2026.csv') as f:
  for part in pd.read_csv(f,usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []),chunksize=350000):
   part=part[part.timestamp<'2019-01-01'];chunks.append(part)
   if len(part)<350000:break
 d=pd.concat(chunks,ignore_index=True);d.index=pd.to_datetime(d.pop('timestamp'),utc=True);assert d.index.is_monotonic_increasing and d.index.is_unique
 return d

def build(d,sym):
 t=d.index.asi8//60_000_000_000; o,h,l,c=[d[x].to_numpy() for x in ['open','high','low','close']]; cost=np.full(len(d),.00018) if sym==0 else np.maximum(d.spread.to_numpy(),.26)+.10
 cache={}
 for tf in [5,15,60]:
  b=d.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna();counts=d.close.resample(f'{tf}min').count().reindex(b.index);at=b.index+pd.Timedelta(minutes=tf); ix=np.searchsorted(t,at.asi8//60_000_000_000);safe=np.minimum(ix,len(t)-1); valid=(ix<len(t))&(t[safe]==at.asi8//60_000_000_000)&(counts.to_numpy()==tf)&(at.year>=2012)&(at.year<=2018)&(at.hour>=6)&(at.hour<20)&(at.dayofweek<5)
  prev=b.close.shift();atr=pd.concat([b.high-b.low,(b.high-prev).abs(),(b.low-prev).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();fast=b.close.ewm(span=20,adjust=False).mean();slow=b.close.ewm(span=80,adjust=False).mean();trend=np.sign(fast-slow); strength=(fast-slow).abs()/atr
  for look in [12,32]:
   top=b.high.shift().rolling(look).max();bot=b.low.shift().rolling(look).min()
   for family in ['breakout','pullback','sweep','trend_sweep']:
    if family=='breakout': buy=(b.close>top)&(trend>0);sell=(b.close<bot)&(trend<0)
    elif family=='pullback':buy=(trend>0)&(strength>0.5)&(b.low<fast)&(b.close>fast)&(b.close>b.open);sell=(trend<0)&(strength>0.5)&(b.high>fast)&(b.close<fast)&(b.close<b.open)
    else:buy=(b.low<bot)&(b.close>bot)&(b.close>b.open);sell=(b.high>top)&(b.close<top)&(b.close<b.open)
    if family=='trend_sweep':buy=buy&(trend>0);sell=sell&(trend<0)
    side=np.where(buy,1,np.where(sell,-1,0));good=valid&(side!=0)&(atr.to_numpy()>cost[safe]*2)&np.isfinite(atr.to_numpy());k=np.flatnonzero(good);ind=ix[k];s=side[k].astype(np.int64);a=atr.to_numpy()[k];m=(at.year.to_numpy()[k]-2012)*12+at.month.to_numpy()[k]-1
    for sl,tp in [(.35,1.),(.5,1.5),(.75,1.5),(.75,2.)]:
     for hold in [120,480]:
      for co in [1,2]:
       e,p,lo,hi,st=outcomes(ind,s,a,sl,tp,hold,t,o,h,l,c,cost*co)
       ar=np.column_stack([t[ind],e,p,lo,hi,st,o[ind],np.full(len(k),1000 if sym==0 else 1),m,np.full(len(k),sym)])
       cache[(tf,look,family,sl,tp,hold,co)]=ar
  print('generated',sym,tf,flush=True)
 return cache

def pack(res,months):
 bal,dd,n,w,g,l,skip,margin,annual=res
 return dict(balance=bal,dd_upper_pct=dd*100,baskets=int(n),monthly=n/months,win_pct=100*w/max(n,1),pf=g/l if l else None,unaffordable=int(skip),max_margin_pct=margin*100,annual=[None if np.isnan(a) else a for a in annual])
def main():
 cs=[]
 for sym in [0,1]:
  d=read(sym);print('data',sym,len(d),d.index[0],d.index[-1],flush=True);cs.append(build(d,sym));del d
 begin=pd.Timestamp('2012-01-01',tz='UTC').value//60_000_000_000;split=pd.Timestamp('2016-01-01',tz='UTC').value//60_000_000_000;end=pd.Timestamp('2019-01-01',tz='UTC').value//60_000_000_000
 # Same configuration per symbol, compare single asset and shared one-position wallet. Fit strictly on 2012-15.
 rows=[]
 for key in cs[0]:
  if key[-1]!=1:continue
  k2=key[:-1]+(2,)
  for scope in ['EUR','XAU','BOTH']:
   def arr(k):
    if scope=='EUR':return cs[0][k]
    if scope=='XAU':return cs[1][k]
    a=np.concatenate([cs[0][k],cs[1][k]]);return a[np.argsort(a[:,0],kind='stable')]
   a=arr(key);b=arr(k2)
   for risk in [.01,.02,.04,.05]:
    train=pack(wallet(a,risk,begin,split),48);stress=pack(wallet(b,risk,begin,split),48)
    rows.append(dict(key=list(key[:-1]),scope=scope,risk=risk,train=train,train2=stress))
 # rank only train, favor positive stress and constraint. Holdout not used for selection.
 def score(r):
  a,b=r['train'],r['train2'];return (min(a['dd_upper_pct'],b['dd_upper_pct'])<60 and max(a['dd_upper_pct'],b['dd_upper_pct'])<60 and min(a['monthly'],b['monthly'])>=15 and min(a['balance'],b['balance'])>100,min(a['balance'],b['balance']))
 rows.sort(key=score,reverse=True); selected=rows[:12]
 for r in selected:
  key=tuple(r['key']);risk=r['risk'];scope=r['scope']
  for co in [1,2]:
   k=key+(co,);a=cs[0][k] if scope=='EUR' else cs[1][k] if scope=='XAU' else np.concatenate([cs[0][k],cs[1][k]])
   a=a[np.argsort(a[:,0],kind='stable')];r[f'holdout{co}']=pack(wallet(a,risk,split,end),36);r[f'continuous{co}']=pack(wallet(a,risk,begin,end),84)
 result=dict(method='Independent M1 OHLC, archive original timestamp labels, one open basket globally, stop-first, full cost at entry, conservative peak-to-trough excursion DD upper bound; not C# or tick replay',periods=['2012-2015 train','2016-2018 holdout','2012-2018 continuous'],configuration_count=len(rows),cost_scenarios=2,train_eligible=sum(score(r)[0] for r in rows),selected=selected,top_train_by_scope={s:next((r for r in rows if r['scope']==s),None) for s in ['EUR','XAU','BOTH']})
 (ROOT/'RIZAN_PHASE_A_M1_TIGHT_SCREEN.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='top_train_by_scope'},indent=2)[:16000],flush=True)
if __name__=='__main__':main()
