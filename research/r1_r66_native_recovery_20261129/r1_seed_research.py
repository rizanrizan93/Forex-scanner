"""Independent price-driven R1 seed approximation, using archived generator and SeedController rules.
Explicitly not native C# parity. Early-window tuning, fixed historical data.
"""
import json,time,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
from seed_combo import read_extended,START,SPLIT,MID,END
ROOT=Path(__file__).resolve().parent
BASES=[(tf,f,lb) for tf in [5,15,60] for f in range(3) for lb in [16,64]]
VECTORS=[(.35,2,60),(.35,3,120),(.75,2,60),(.75,3,120),(1.25,4,120),(1.25,4,240)]

def agg(m,tf):
 g=m.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last'});g['count']=m.close.resample(f'{tf}min').count();g=g.dropna();pc=g.close.shift().fillna(g.open);g['atr']=pd.concat([g.high-g.low,(g.high-pc).abs(),(g.low-pc).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();return g

def build(d,cut):
 t=d.index.asi8//60000000000;higher={};cache={};out={}
 for tf in [60,240]:
  h=agg(d,tf);h['trend']=np.sign(h.close.ewm(span=20,adjust=False).mean()-h.close.ewm(span=80,adjust=False).mean());h.index+=pd.Timedelta(minutes=tf);higher[tf]=h[['trend','count']]
 for tf,fam,lb in BASES:
  if tf not in cache:
   h=agg(d,tf);at=h.index+pd.Timedelta(minutes=tf);mins=at.asi8//60000000000;idx=np.searchsorted(t,mins);safe=np.minimum(idx,len(t)-1);common=(h['count'].to_numpy()==tf)&(mins>=START)&(mins<cut)&(at.dayofweek<5)&(at.hour<20)&(idx<len(t))&(t[safe]==mins)&np.isfinite(h.atr)&(h.atr>0);tr={}
   for ht in [60,240]:
    src=higher[ht];j=src.index.get_indexer(at,method='pad');jj=np.maximum(j,0);age=(at.asi8-src.index.asi8[jj])/60e9;valid=(j>=0)&(age>=0)&(age<=2*ht)&(src['count'].to_numpy()[jj]==ht);tr[ht]=np.where(valid,src.trend.to_numpy()[jj],0)
   cache[tf]=h,at,idx,common,tr
  h,at,idx,common,tr=cache[tf];hi=h.high.shift().rolling(lb).max();lo=h.low.shift().rolling(lb).min();atr=h.atr;cp=(h.close-h.low)/(h.high-h.low).replace(0,np.nan);fast=h.close.ewm(span=lb,adjust=False).mean();slow=h.close.ewm(span=4*lb,adjust=False).mean()
  if fam==0:buy=(h.close>hi+.05*atr)&(h.close>h.open);sell=(h.close<lo-.05*atr)&(h.close<h.open)
  elif fam==1:buy=(h.low<lo)&(h.close>lo+.05*atr)&(h.close>h.open)&(cp>=.65);sell=(h.high>hi)&(h.close<hi-.05*atr)&(h.close<h.open)&(cp<=.35)
  else:buy=(fast>slow)&(h.low<=fast)&(h.close>fast)&(h.close>h.high.shift())&(h.close>h.open);sell=(fast<slow)&(h.high>=fast)&(h.close<fast)&(h.close<h.low.shift())&(h.close<h.open)
  a=[]
  for side,test in [(1,buy),(-1,sell)]:
   k=np.flatnonzero(common.to_numpy()&(np.arange(len(h))>=max(4*lb,80))&test.to_numpy());ii=idx[k];a.append(np.column_stack([ii,np.full(len(k),side),atr.to_numpy()[k],h.low.to_numpy()[k]-.05*atr.to_numpy()[k] if side==1 else h.high.to_numpy()[k]+.05*atr.to_numpy()[k],1+2*(tr[60][k]==side)+4*(tr[240][k]==side)]))
  a=np.concatenate(a);out[tf,fam,lb]=a[np.argsort(a[:,0],kind='stable')]
 return out
@njit
def tape(a,t,o,h,l,c,spread,sym,sl,tp,hold,co):
 # Shadow outcome for each causal candidate. Fee, slippage and funding model based on archived R1; bid OHLC with entry spread.
 res=np.zeros((len(a),10));n=0;slip=(.00001 if sym==0 else .05)*co;fee=(.00003 if sym==0 else .03)*co;minimum=.00005 if sym==0 else .5
 for row in a:
  i=int(row[0]);sg=row[1];atr=row[2];anchor=row[3];trend=row[4];bid=o[i];sp=spread[i];entry=bid+(sp if sg>0 else 0)+sg*slip;an=anchor+(sp if sg<0 else 0)
  if sg*(bid-anchor)<=0:continue
  dist=max(sl*atr,sg*(entry-an),minimum);st=entry-sg*dist;target=entry+sg*tp*dist;fundrate=(.00002 if sym==0 else .00005)*co;per=dist+2*fee+slip+entry*fundrate*hold/1440;ec=sp+slip+fee
  if (tp*dist-2*fee-slip)/per<.8:continue
  deadline=min(t[i]+hold,t[i]//1440*1440+1200);j=i;mn=-ec;mx=-ec;ex=entry
  while j<len(t):
   # Bid for long exit, ask for short exit. Use current spread for short OHLC.
   spj=spread[j] if sg<0 else 0.;op=o[j]+spj;lo=l[j]+spj;hi=h[j]+spj;a0=sg*(op-entry)
   if sg*(op-st)<=0:ex=op-sg*slip;mn=min(mn,sg*(ex-entry)-2*fee);break
   if sg*(op-target)>=0:ex=target;mx=max(mx,tp*dist-2*fee);break
   if t[j]>=deadline:ex=op-sg*slip;break
   adverse=lo-entry if sg>0 else entry-hi;fav=hi-entry if sg>0 else entry-lo
   if adverse<=-dist:ex=st-sg*slip;mn=min(mn,sg*(ex-entry)-2*fee);break
   mn=min(mn,adverse-2*fee)
   if fav>=tp*dist:ex=target;mx=max(mx,tp*dist-2*fee);break
   mx=max(mx,fav-2*fee);ex=c[j]+spj-sg*slip
   if j+1==len(t):break
   j+=1
  funding=entry*fundrate*(t[j]-t[i])/1440;net=sg*(ex-entry)-2*fee-funding
  res[n]=np.array([t[i],t[j],sg,trend,net,min(mn,net)-funding,max(mx,net),per,entry,ec]);n+=1
 return res[:n]
@njit
def run(a,risk,tr,dr,daily,sym,b,e,guard):
 bal=100.;peak=100.;dd=0.;busy=-1;day=-1;count=0;n=0;wins=0;gain=0.;loss=0.;skip=0;handoff=-1;day125=-1;mo=0;minbal=100.;step=1000. if sym==0 else 1.;cap=2e6 if sym==0 else 2000.
 for row in a:
  t,x,sg,trend,p,lo,hi,per,entry,ec=row
  if t<b or t>=e:continue
  if x>=e or t<=busy:continue
  if tr and (int(trend)&tr)!=tr:continue
  if dr and sg!=dr:continue
  daynow=int(t)//1440
  if daynow!=day:count=0;day=daynow
  if count>=daily:continue
  rr=risk;d=1-bal/peak
  if guard and d>.25:rr*=.5 if d<.4 else .2
  if d>=.58:continue
  q=np.floor(min(bal*rr/(per+rr*ec),bal*.5/(entry/200+.5*ec),cap)/step)*step
  if q<step:skip+=1;continue
  peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);v=q*p;bal+=v;peak=max(peak,bal);dd=max(dd,1-bal/peak);minbal=min(minbal,bal);busy=x+(60 if v<0 else 5);n+=1;count+=1;wins+=v>0;gain+=max(v,0);loss+=max(-v,0)
  if handoff<0 and bal>=125:handoff=int(x);day125=(int(x)-b)/1440
  if bal<=0:break
 return bal,dd*100,n,wins,gain,loss,skip,day125,minbal

def pack(r):return dict(balance=r[0],dd_proxy_pct=r[1],baskets=r[2],win_pct=100*r[3]/max(1,r[2]),pf=r[4]/r[5] if r[5]>0 else None,unaffordable=r[6],days_to125=r[7],minimum_cash=r[8])

def main():
 st=time.monotonic();configs=[];checks=[];rng=np.random.default_rng(20261129)
 # stage A only: select using 2012–15, holdout 2016–18; no retuning to later data in this script.
 for sym in [0,1]:
  d=read_extended(sym);d=d[d.index<pd.Timestamp(MID,unit='m',tz='UTC')];raw=build(d,MID);prefix=build(d[d.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')],SPLIT);t=d.index.asi8//60000000000;splitidx=np.searchsorted(t,SPLIT)
  for k,v in raw.items():assert np.array_equal(v[v[:,0]<splitidx],prefix[k]),(sym,k)
  checks.append(dict(symbol=sym,all18_base_prefix=True,signals=sum(map(len,prefix.values()))));del prefix
  o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.full(len(t),.00001) if sym==0 else np.maximum(d.spread.to_numpy(),.0)
  for key,a in raw.items():
   for vec in VECTORS:
    tapes=[tape(a,t,o,h,l,c,sp,sym,*vec,co) for co in [1,2]]
    # Parameter grid predeclared. Risk <=5%, exact original 8% excluded from promotion.
    for risk in [.02,.035,.05]:
     for tr in [0,2,4,6]:
      for dr in [0,1,-1]:
       for daily in [2,4]:
        args=(risk,tr,dr,daily,sym);rr=[pack(run(v,*args,START,SPLIT,True)) for v in tapes];ok=max(x['dd_proxy_pct'] for x in rr)<60 and min(x['balance'] for x in rr)>100;freq=min(x['baskets'] for x in rr)>=720;rank=(int(ok and freq),int(ok),min(x['balance'] for x in rr));configs.append((rank,dict(symbol=sym,base=list(key),vector=list(vec),risk=risk,trend_mask=tr,direction=dr,daily=daily,train=rr)))
   print('BASE',sym,key,len(a),'grid',len(configs),'seconds',round(time.monotonic()-st,1),flush=True)
  del d,raw,tapes
 configs.sort(key=lambda x:x[0],reverse=True);train=[x[1] for x in configs];(ROOT/'r1_seed_training.json').write_text(json.dumps(dict(status='R1_APPROX_TRAIN',prefix=checks,configs=len(train),rows=train),indent=2));final=[]
 for sym in [0,1]:
  d=read_extended(sym);d=d[d.index<pd.Timestamp(MID,unit='m',tz='UTC')];raw=build(d,MID);t=d.index.asi8//60000000000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.full(len(t),.00001) if sym==0 else np.maximum(d.spread.to_numpy(),0.);cache={}
  # Top 30 per asset, selected only on training. Preserve exact frozen R1 vector diagnostic if absent.
  chosen=[(i+1,r) for i,r in enumerate(train) if r['symbol']==sym][:30]
  for rank,r in chosen:
   key=tuple(r['base']);vec=tuple(r['vector']);k=key+vec
   if k not in cache:cache[k]=[tape(raw[key],t,o,h,l,c,sp,sym,*vec,co) for co in [1,2]]
   args=(r['risk'],r['trend_mask'],r['direction'],r['daily'],sym);row=dict(rank=rank,**r,holdout=[pack(run(v,*args,SPLIT,MID,True)) for v in cache[k]],continuous=[pack(run(v,*args,START,MID,True)) for v in cache[k]]);final.append(row)
  del d,raw,cache
 report=dict(status='R1_APPROX_PHASE_A_NOT_NATIVE_CSHARP',method='Original generator family formulas and SeedController anchor, trend, fee, time, cooldown and daily limit approximated on M1 bid OHLC, no deposits/reset, stop-first, cost1/2 spread unchanged, conservative excursion DD proxy, risk cap5%; no independent OOS; force-exclude potential terminal crossing trades in screening, so not final causal portfolio evidence.',configurations=len(train),cost_scenarios=2,finalists=final,prefix=checks,train_eligible=sum(x[0][1] for x in configs),train_eligible_and_freq=sum(x[0][0] for x in configs));(ROOT/'r1_seed_results.json').write_text(json.dumps(report,indent=2));print('FINISHED',len(train),len(final),flush=True)
if __name__=='__main__':main()
