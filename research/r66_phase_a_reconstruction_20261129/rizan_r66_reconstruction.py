"""Independent R66-inspired adaptive reconstruction; NOT original R66 parity.
Historical M1 OHLC, no live orders, one shared wallet, conservative DD bound.
"""
import sys, json, hashlib, itertools
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
from rizan_phase_a_tight_screen import outcomes,read
ROOT=Path('/mnt/data')
T=lambda d:pd.Timestamp(d,tz='UTC').value//60_000_000_000
BEGIN=T('2012-01-01');END=T('2019-01-01')
# [entry,exit,pnl,low,high,stop,price,step,month,symbol,regime,module]
def generate(d,sym):
 t=d.index.asi8//60_000_000_000; o,h,l,c=[d[x].to_numpy() for x in ['open','high','low','close']]; cost=np.full(len(d),.00018) if sym==0 else np.maximum(d.spread.to_numpy(),.26)+.10
 b4=d.resample('240min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna(); count=d.close.resample('240min').count().reindex(b4.index); b4=b4[count==240]; p=b4.close.shift(); a4=pd.concat([b4.high-b4.low,(b4.high-p).abs(),(b4.low-p).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean(); f=b4.close.ewm(span=20,adjust=False).mean(); s=b4.close.ewm(span=80,adjust=False).mean(); spread=(f-s)/a4; shock=(a4>a4.rolling(60,min_periods=30).median()*2.0); reg=np.where(shock,3,np.where((spread>.75)&(f.diff(2)>0),0,np.where((spread<-.75)&(f.diff(2)<0),1,2))); regat=(b4.index+pd.Timedelta(hours=4)).asi8//60_000_000_000
 stores={}
 for tf in [5,15,60]:
  b=d.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna(); ct=d.close.resample(f'{tf}min').count().reindex(b.index); at=b.index+pd.Timedelta(minutes=tf); tm=at.asi8//60_000_000_000; ix=np.searchsorted(t,tm); safe=np.minimum(ix,len(t)-1); ri=np.searchsorted(regat,tm,side='right')-1; rs=np.maximum(ri,0); rg=reg[rs];valid=(ix<len(t))&(t[safe]==tm)&(ct.to_numpy()==tf)&(ri>=80)&(tm-regat[rs]<=480)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<20)&(rg!=3)
  p=b.close.shift(); atr=pd.concat([b.high-b.low,(b.high-p).abs(),(b.low-p).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean(); fast=b.close.ewm(span=20,adjust=False).mean(); slow=b.close.ewm(span=80,adjust=False).mean(); trend=np.sign(fast-slow)
  for look in [12,32]:
   top=b.high.shift().rolling(look).max();bot=b.low.shift().rolling(look).min()
   for fam in range(3):
    if fam==0: buy=(b.close>top)&(trend>0);sell=(b.close<bot)&(trend<0)
    elif fam==1: buy=(trend>0)&(b.low<fast)&(b.close>fast)&(b.close>b.open);sell=(trend<0)&(b.high>fast)&(b.close<fast)&(b.close<b.open)
    else: buy=(b.low<bot)&(b.close>bot)&(b.close>b.open);sell=(b.high>top)&(b.close<top)&(b.close<b.open)
    side=np.where(buy,1,np.where(sell,-1,0));good=valid&(side!=0)&(atr.to_numpy()>cost[safe]*2)&np.isfinite(atr.to_numpy());k=np.flatnonzero(good);ind=ix[k];ss=side[k].astype(np.int64);aa=atr.to_numpy()[k];m=(at.year.to_numpy()[k]-2012)*12+at.month.to_numpy()[k]-1
    for si,(sl,tp,hold) in enumerate([(.5,1.5,120),(1.,2.,480),(1.5,3.,720)]):
     mod=((([5,15,60].index(tf)*2+[12,32].index(look))*3+fam)*3+si); key=(sym,mod)
     for co in [1,2]:
      e,p,lo,hi,st=outcomes(ind,ss,aa,sl,tp,hold,t,o,h,l,c,cost*co)
      ar=np.column_stack([t[ind],e,p,lo,hi,st,o[ind],np.full(len(k),1000 if sym==0 else 1),m,np.full(len(k),sym),rg[k],np.full(len(k),mod)])
      stores[(key,co)]=ar
  print('generated',sym,tf,flush=True)
 return stores
@njit
def simulate(a,risk,guard,boost):
 bal=100.;peak=100.;dd=0.;busy=-1.;cnt=0;wins=0;gp=0.;gl=0.;skip=0;monthly=np.zeros(84,np.int64);annual=np.full(7,100.);minbal=100.;maxmargin=0.
 for row in a:
  t,e,p,lo,hi,st,price,step,month,sym,reg,mod=row[:12]
  if t<=busy or e>=END or not 0<=month<84:continue
  dr=1-bal/peak;factor=1.
  if guard:
   if dr>=.45:factor=.20
   elif dr>=.35:factor=.4
   elif dr>=.25:factor=.65
   elif dr>=.15:factor=.85
  rr=risk*factor*(boost if bal<125 else 1.)
  qty=np.floor(min(bal*rr/st,bal*100/price)/step)*step
  if qty<step:skip+=1;continue
  peak=max(peak,bal+qty*hi);dd=max(dd,1-(bal+qty*lo)/peak);maxmargin=max(maxmargin,qty*price/(200*bal));v=qty*p;bal+=v;peak=max(peak,bal);busy=e;cnt+=1;wins+=v>0;gp+=max(v,0);gl+=max(-v,0);monthly[int(month)]+=1;annual[int(month)//12:]=bal;minbal=min(minbal,bal)
  if bal<=0:break
 return bal,dd,cnt,wins,gp,gl,skip,maxmargin,annual,monthly,minbal

def metrics(r):
 b,d,n,w,g,l,sk,margin,annual,monthly,mn=r;return dict(balance=b,dd_upper_pct=d*100,baskets=int(n),monthly_mean=n/84,win_pct=100*w/max(1,n),pf=g/l if l else None,unaffordable=int(sk),margin_pct=margin*100,annual=annual.tolist(),monthly=monthly.tolist(),min_balance=mn)

def choose(stores,lookback,mincount,penalty,threshold):
 # At each quarter boundary use only settled opportunities in trailing window. Both costs must have positive lower confidence edge.
 out={1:[],2:[]}; switches=[]
 for q in pd.date_range('2012-04-01','2018-10-01',freq='QS',tz='UTC'):
  start=q.value//60_000_000_000;end=(q+pd.DateOffset(months=3)).value//60_000_000_000;lb=(q-pd.DateOffset(months=lookback)).value//60_000_000_000
  best={}
  for (key,co),a in stores.items():
   if co!=1:continue
   sym,mod=key;b=stores[(key,2)]
   for reg in range(3):
    scores=[]
    for v in (a,b):
     ix=(v[:,0]>=lb)&(v[:,1]<start)&(v[:,10]==reg);r=v[ix,2]/v[ix,5]
     if len(r)<mincount:break
     scores.append(float(r.mean()-penalty*r.std()/np.sqrt(len(r))))
    if len(scores)!=2:continue
    score=min(scores)
    if score>threshold and ( (sym,reg) not in best or score>best[(sym,reg)][0]):best[(sym,reg)]=(score,key)
  for (sym,reg),(score,key) in best.items():
   switches.append([str(q.date()),sym,reg,key[1],score])
   for co in [1,2]:
    v=stores[(key,co)];vv=v[(v[:,0]>=start)&(v[:,0]<end)&(v[:,10]==reg)];out[co].append(np.column_stack([vv,np.full(len(vv),score)]))
 result={}
 for co,parts in out.items():
  a=np.concatenate(parts) if parts else np.empty((0,13));result[co]=a[np.lexsort((-a[:,12],a[:,0]))]
 return result,switches

def main():
 stores={}
 for sym in [0,1]:
  d=read(sym);print('data',sym,len(d),flush=True);stores.update(generate(d,sym));del d
 rows=[]
 for lb,mc,pen,thr in itertools.product([6,12,24],[15,35],[0.,.75],[0.,.025]):
  a,sw=choose(stores,lb,mc,pen,thr)
  for risk,guard,boost in itertools.product([.02,.035,.05],[False,True],[1.]):
   m={str(co):metrics(simulate(a[co],risk,guard,boost)) for co in [1,2]};rows.append(dict(lookback=lb,mincount=mc,penalty=pen,threshold=thr,risk=risk,guard=guard,boost=boost,selected_quarter_regimes=len(sw),metrics=m))
  print('router',lb,mc,pen,thr,'selections',len(sw),flush=True)
 def score(r):
  m=list(r['metrics'].values());return (all(x['dd_upper_pct']<60 and x['monthly_mean']>=15 for x in m),min(x['balance'] for x in m))
 rows.sort(key=score,reverse=True)
 report={'status':'INDEPENDENT_APPROXIMATION_NOT_ORIGINAL_R66','method':'M1 OHLC stop-first, one shared wallet, no deposits, lot steps, max 50% margin, conservative intra-basket DD upper bound, quarterly router selects positive cost-normalized lower-confidence expectancy from settled prior opportunities; first quarter warmup; original archive UTC labels not corrected; not native C# or real ticks. Entire 2012–2018 grid retrospective, no independent final holdout.','modules_per_symbol':54,'router_variants':24,'configurations':len(rows),'best':rows[:10],'target_pass':sum(all(x['balance']>=1864411.39 and x['dd_upper_pct']<60 and x['monthly_mean']>=15 for x in r['metrics'].values()) for r in rows)}
 (ROOT/'RIZAN_R66_APPROX_RECONSTRUCTION_20261129.json').write_text(json.dumps(report,indent=2));print('BEST',json.dumps(rows[0]),flush=True)
if __name__=='__main__':main()
