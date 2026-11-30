"""Independent H1 screening; no integration with RIZAN LIVE.
Train 2012-15 only, lock before later validation. Conservative stop-first OHLC execution.
Portfolio grid uses monthly log-return sleeves (proxy); shortlisted exact H1 single-wallet
event replay enforces one position, min lot, margin, risk caps and gaps. No native claim.
"""
import os
os.environ['NUMBA_NUM_THREADS']='2';os.environ['OPENBLAS_NUM_THREADS']='1'
import json,itertools,datetime as dt,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
UTC=dt.timezone.utc
def stamp(y):return int(dt.datetime(y,1,1,tzinfo=UTC).timestamp())
START=stamp(2012);SPLIT=stamp(2016);PHASE=stamp(2019);CONF=stamp(2023);END=int(dt.datetime(2026,11,13,3,tzinfo=UTC).timestamp())
MONTHS=179
CUTS=[START,SPLIT,PHASE,CONF,END]
VECTORS=[(.75,2.,12),(1.25,3.,24),(1.5,5.,48),(2.,3.,72)]
@njit
def outcomes(a,ix,side,atr,anchor,sl,tp,hold,spread,fee,slip):
 out=np.empty((len(ix),2,6))
 for k in range(len(ix)):
  i=ix[k];base=a[i,1]
  for co in range(2):
   c=co+1;sp=spread*c;fc=fee*c;ss=slip*c
   entry=base+(sp if side>0 else 0)+side*ss
   dist=max(sl*atr[k],side*(entry-anchor[k]),sp*3)
   stop=entry-side*dist;target=entry+side*tp*dist
   # Hold in elapsed hours; gap exits execute at next observed open.
   deadline=a[i,0]+hold*3600
   lo=0.;hi=0.;pnl=0.;ex=a[i,0]+3600
   for j in range(i,len(a)):
    t=a[j,0];op=a[j,1]+(sp if side<0 else 0)
    adverse=(a[j,3] if side>0 else a[j,2])+(sp if side<0 else 0)
    favorable=(a[j,2] if side>0 else a[j,3])+(sp if side<0 else 0)
    if side*(op-stop)<=0 or side*(op-target)>=0 or t>=deadline:
     pnl=side*(op-entry)-ss-2*fc;lo=min(lo,pnl);hi=max(hi,pnl);ex=t;break
    if side*(adverse-stop)<=0:
     pnl=-dist-ss-2*fc;lo=min(lo,pnl);ex=t+3600;break
    lo=min(lo,side*(adverse-entry)-2*fc)
    if side*(favorable-target)>=0:
     pnl=tp*dist-ss-2*fc;hi=max(hi,pnl);ex=t+3600;break
    hi=max(hi,side*(favorable-entry)-2*fc)
    pnl=side*(a[j,4]+(sp if side<0 else 0)-entry)-ss-2*fc;ex=t+3600
   per=dist+ss+2*fc
   out[k,co]=np.array([ex,pnl,lo,hi,per,entry])
 return out
@njit
def run(t,sym,ev,risk,start,end,co):
 b=100.;peak=b;dd=0.;busy=-1.;n=0;wins=0;gain=0.;loss=0.;last=0
 for i in range(len(t)):
  at=t[i]
  if at<start or at>=end or at<busy or risk[i]<=0:continue
  x=ev[i,co]
  # At the split do not use a trade crossing the boundary to rank it.
  # Entry is allowed; no result is recognized until settlement. Skip subsequent trades.
  if x[0]>=end:busy=x[0];continue
  if dd>=.6 or b<=0:break
  step=1000. if sym[i]==0 else 1.; cap=2e6 if sym[i]==0 else 2000.
  r=risk[i];q=np.floor(min(cap,b*r/x[4],b*.5*200/x[5])/step)*step
  if q<step:continue
  # Conservative equity drawdown bound: favorable excursion precedes adverse excursion.
  peak=max(peak,b+q*x[3]);dd=max(dd,1-(b+q*x[2])/peak)
  v=q*x[1];b+=v;peak=max(peak,b);dd=max(dd,1-b/peak);n+=1;wins+=v>0;gain+=max(v,0.);loss+=max(-v,0.);busy=x[0];last=busy
 return np.array([b,dd,n,wins,gain,loss,last])
@njit
def sleeve(t,ev,start,end,co,month_edges):
 # Fractional constant-risk sleeve for screening, no actual volume constraints.
 b=100.;busy=-1.;out=np.zeros(len(month_edges)-1)
 for i in range(len(t)):
  if t[i]<start or t[i]>=end or t[i]<busy:continue
  x=ev[i,co];busy=x[0]
  if busy>=end:continue
  r=.01*x[1]/x[4]
  if r<=-1:raise ValueError('unit sleeve loss exceeds capital')
  j=np.searchsorted(month_edges,busy,side='right')-1
  if j>=0 and j<len(out):out[j]+=np.log1p(r)
 return out
def features(a,tf,side,lb,fam,gate):
 d=pd.DataFrame(a[:,1:5],index=pd.to_datetime(a[:,0],unit='s',utc=True),columns=['o','h','l','c'])
 g=d.resample(f'{tf}h',label='right',closed='left').agg({'o':'first','h':'max','l':'min','c':'last'}).dropna()
 cnt=d.c.resample(f'{tf}h',label='right',closed='left').count().reindex(g.index)
 o,h,l,c=(g[k] for k in ('o','h','l','c'));prev=c.shift()
 tr=pd.concat([h-l,(h-prev).abs(),(l-prev).abs()],axis=1).max(axis=1);atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
 trend=(c.ewm(span=20,adjust=False).mean()-c.ewm(span=80,adjust=False).mean())/atr
 top=h.shift().rolling(lb).max();bot=l.shift().rolling(lb).min();boundary=top if side==1 else bot
 body=side*(c-o);cl=(c-l)/(h-l).replace(0,np.nan);pos=cl if side==1 else 1-cl
 if fam=='break':sig=(side*(c-boundary)>.05*atr)&(body>.3*atr)
 elif fam=='compression':sig=(side*(c-boundary)>.05*atr)&(body>.5*atr)&(atr.shift()<.8*atr.shift().rolling(40).median())
 elif fam=='sweep':
  other=bot if side==1 else top;ext=l if side==1 else h
  sig=(side*(ext-other)<0)&(side*(c-other)>0)&(pos>.6)&(body>0)
 elif fam=='retest':
  br=(side*(c-boundary)>.05*atr)&(body>.4*atr);ref=boundary.where(br).shift().ffill(limit=3);ext=l if side==1 else h
  sig=(side*(ext-ref)<=.15*atr)&(side*(c-ref)>.05*atr)&(body>0)
 elif fam=='pullback':
  ema=c.ewm(span=20,adjust=False).mean();ext=l if side==1 else h
  sig=(side*(ext-ema)<0)&(side*(c-ema)>0)&(body>.15*atr)
 else:
  mean=c.shift().rolling(lb).mean();sig=(side*(c-mean)<-.7*atr)&(pos>.65)&(body>0)
 valid=(cnt==tf)&(np.arange(len(g))>=160)&(atr>0)&(sig)
 if gate==1:valid&=(side*trend>.5)
 if gate==2:valid&=(abs(trend)<.65)
 times=g.index.asi8//10**9;ix=np.searchsorted(a[:,0],times)
 safe=np.minimum(ix,len(a)-1);valid&=(ix<len(a))&(a[safe,0]==times)&(times>=START)&(times<END)
 k=np.flatnonzero(valid);anchor=(l-.05*atr if side==1 else h+.05*atr).to_numpy()[k]
 return ix[k],atr.to_numpy()[k],anchor
def select_group(mods,grp):
 a=[m for m in mods if m['group']==grp and m['eligible']]
 a.sort(key=lambda m:(-m['score'],m['id']))
 # retain diversity across family/timeframe, no held-out information.
 used=set();chosen=[]
 for m in a:
  k=(m['fam'],m['tf'])
  if k in used:continue
  used.add(k);chosen.append(m)
  if len(chosen)==8:break
 if len(chosen)<8:
  for m in a:
   if m not in chosen:chosen.append(m)
   if len(chosen)==8:break
 return chosen
def main():
 edges=np.array([int(x.timestamp()) for x in pd.date_range('2012-01-01','2026-12-01',freq='MS',tz='UTC')])
 mods=[];store={};count=0;families=0;prefix=0
 for sym,name in enumerate(('EURUSD','XAUUSD')):
  a=np.load(f'public_h1/{name}.npy');pre=a[a[:,0]<SPLIT]
  for side,tf,lb,fam,gate in itertools.product((1,-1),(1,4,12),(8,16,32),('break','compression','sweep','retest','pullback','meanrev'),(0,1,2)):
   families+=1
   ix,atr,anchor=features(a,tf,side,lb,fam,gate)
   i2,a2,b2=features(pre,tf,side,lb,fam,gate);mask=a[ix,0]<SPLIT
   assert np.array_equal(ix[mask],i2) and np.allclose(atr[mask],a2,rtol=1e-12,atol=1e-12) and np.allclose(anchor[mask],b2,rtol=1e-12,atol=1e-12)
   prefix+=len(i2)
   if len(i2)<30:continue
   for vi,v in enumerate(VECTORS):
    count+=1
    ev=outcomes(a,ix,side,atr,anchor,*v,.00012 if sym==0 else .30,.00003 if sym==0 else .03,.00002 if sym==0 else .05)
    t=a[ix,0];sy=np.full(len(t),sym);rr=np.full(len(t),.02)
    train=[run(t,sy,ev,rr,START,SPLIT,co).tolist() for co in range(2)]
    logs=np.array([sleeve(t,ev,START,SPLIT,co,edges[:49]) for co in range(2)])
    elig=min(x[0] for x in train)>100 and max(x[1] for x in train)<.55 and min(x[2] for x in train)>=30
    m=dict(id=count,group=sym*2+int(side<0),symbol=name,side=side,tf=tf,lb=lb,fam=fam,gate=gate,vector=vi,train=train,eligible=bool(elig),score=float(min(np.log(x[0]/100) for x in train)))
    mods.append(m)
    if elig:store[count]=(t,sy,ev,logs)
  print('MODULE_PROGRESS',name,'families',families,'configs',count,'eligible',len(store),flush=True)
 groups=[select_group(mods,g) for g in range(4)]
 if any(len(g)<8 for g in groups):raise RuntimeError(f'Not enough profitable training candidates: {[len(g) for g in groups]}')
 # Enumerate 8 candidates × 4 allocations per group = 32^4 exact distinct portfolios.
 weights=np.array([.25,.50,.75,1.0])
 sleeves=np.array([[store[m['id']][3]*w for m in group for w in weights] for group in groups])
 n=32**4;best=[];passed=0;records=[]
 for start in range(0,n,8192):
  j=np.arange(start,min(n,start+8192));ind=np.stack([(j//(32**k))%32 for k in range(4)],axis=1)
  logs=sum(sleeves[g,ind[:,g]] for g in range(4));c=np.cumsum(logs,axis=2)
  peak=np.maximum.accumulate(np.maximum(c,0),axis=2);dd=(1-np.exp(np.min(c-peak,axis=2))).max(axis=1)
  score=c[:,:,-1].min(axis=1);good=(score>0)&(dd<.40)
  passed+=int(good.sum())
  records.extend(np.column_stack([j,score,dd]).tolist())
  for k in np.argsort(np.where(good,score,-np.inf))[-12:]:
   if good[k]:best.append((float(score[k]),int(j[k])))
 best.sort(reverse=True)
 np.savez_compressed('PORTFOLIO_GRID_TRAINING.npz',metrics=np.array(records))
 # Exact event-level re-evaluation of top 64 training-only proxy portfolios.
 def exact(index,start,end):
  ids=[];t=[];sy=[];ev=[];r=[]
  for g in range(4):
   k=(index//32**g)%32;m=groups[g][k//4];w=weights[k%4];a,b,c,_=store[m['id']]
   ids.append([m['id'],float(w)]);t.append(a);sy.append(b);ev.append(c);r.append(np.full(len(a),.02*w))
  t=np.concatenate(t);sy=np.concatenate(sy);ev=np.concatenate(ev);r=np.concatenate(r);ix=np.argsort(t,kind='stable')
  return ids,[run(t[ix],sy[ix],ev[ix],r[ix],start,end,co).tolist() for co in range(2)]
 finalists=[]
 for score,index in best[:64]:
  ids,tr=exact(index,START,SPLIT)
  finalists.append(dict(index=index,modules=ids,proxy_score=score,train=tr,score=min(x[0] for x in tr),dd=max(x[1] for x in tr)))
 elig=[m for m in finalists if m['score']>100 and m['dd']<.55 and min(x[2] for x in m['train'])>=30]
 elig.sort(key=lambda m:(-m['score'],m['dd']))
 selected=None
 if elig:
  selected=elig[0]
  selected['validation']=[exact(selected['index'],a,b)[1] for a,b in zip(CUTS[1:-1],CUTS[2:])]
  selected['continuous']=exact(selected['index'],START,END)[1]
  selected['phase_a']=exact(selected['index'],START,PHASE)[1]
  selected['training_only_locked']=True
 # Independent standalone finalists chosen before examining validation.
 standalone=[]
 for group in groups:
  for m in group[:3]:
   z=dict(m);t,sy,ev,_=store[m['id']];rr=np.full(len(t),.02)
   z['validation']=[[run(t,sy,ev,rr,a,b,co).tolist() for co in range(2)] for a,b in zip(CUTS[1:-1],CUTS[2:])]
   z['continuous']=[run(t,sy,ev,rr,START,END,co).tolist() for co in range(2)]
   z['phase_a']=[run(t,sy,ev,rr,START,PHASE,co).tolist() for co in range(2)]
   standalone.append(z)
 report=dict(classification='PUBLIC_H1_OHLC_STANDALONE_SCREEN_NOT_NATIVE',families=families,module_configs=count,eligible_modules=len(store),prefix_signals=prefix,grid_configs=n,grid_training_passes=passed,exact_train_finalists=len(finalists),exact_eligible=len(elig),groups=groups,selected=selected,standalone=standalone,metrics=['balance','conservative_model_dd','baskets','wins','gross_gain','gross_loss','last_exit'],limits=['Public H1 bid feed, not original private M1; fixed cost and spread assumptions; no funding or broker capacity certification.','Stop first when both barriers touched; conservative excursion bound, not native floating DD.','Grid is monthly fractional sleeve approximation; top 64 exact H1 single-wallet event re-evaluation; no claim of one million order replays.','Training ends 2015; separate later windows reset to $100 diagnostically; continuous replay no reset. Historical periods previously studied, no untouched independent OOS.','No BTC in this batch; no LIVE integration.'])
 Path('STANDALONE_ALPHA_ACTUAL.json').write_text(json.dumps(report,indent=2));Path('STANDALONE_MODULE_TRAINING.json').write_text(json.dumps(mods,indent=2));Path('EXACT_FINALISTS.json').write_text(json.dumps(finalists,indent=2))
 print('STANDALONE_ACTUAL_SUMMARY '+json.dumps({k:v for k,v in report.items() if k not in ('groups','standalone')},separators=(',',':')),flush=True)
 print('STANDALONE_FINALISTS '+json.dumps(standalone,separators=(',',':')),flush=True)
if __name__=='__main__':main()
