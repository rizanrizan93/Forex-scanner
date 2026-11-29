"""Quarterly walk-forward conditional-expectancy entry. All labels must settle before fit.
Price-derived features closed at decision time; native tape contains no outcomes.
Training selection 2012-15, repeated historical validation 2016-18; no independent OOS.
"""
from regime_expansion import ROOT,DT,T,START,SPLIT,MID,END,read,aligned,evaluate
from r1_seed_research import agg
import numpy as np,pandas as pd,json,hashlib,itertools,time
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
VECTORS=[(.75,2.,120),(1.25,4.,240)]
NATIVE=[(1,1,2),(2,3,3)]
RISK=[.02,.03,.04,.05]

def generate(d,tf):
 t=d.index.asi8//60_000_000_000;h=agg(d,tf);a=h.atr;cl=h.close;hi=h.high;lo=h.low;op=h.open;at=h.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);common=(h['count'].to_numpy()==tf)&(tm>=START)&(tm<END)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<17)&(ix<len(t))&(t[safe]==tm)&(a.to_numpy()>0)&(np.arange(len(h))>=240)
 f={}
 for look in [1,3,6,12,24,64]:
  f[f'ret{look}']=(cl-cl.shift(look))/a
 for look in [12,32,64]:
  ma=cl.ewm(span=look,adjust=False).mean();f[f'ma{look}']=(cl-ma)/a;top=hi.shift().rolling(look).max();bot=lo.shift().rolling(look).min();f[f'range{look}']=(cl-bot)/(top-bot).replace(0,np.nan)-.5
 f['body']=(cl-op)/a;f['upper']=(hi-np.maximum(op,cl))/a;f['lower']=(np.minimum(op,cl)-lo)/a;f['vrel']=a/a.shift().rolling(80,min_periods=60).median();f['ar']=a/cl*1e4;f['hr']=np.asarray(at.hour)+np.asarray(at.minute)/60;f['weekday']=np.asarray(at.dayofweek)
 for ht in [60,240,1440]:
  b=agg(d,ht);v=(b.close-b.close.ewm(span=48,adjust=False).mean())/b.atr;v2=(b.close.ewm(span=12,adjust=False).mean()-b.close.ewm(span=48,adjust=False).mean())/b.atr;vol=b.atr/b.atr.shift().rolling(40,min_periods=30).median();b.index+=pd.Timedelta(minutes=ht);j=b.index.get_indexer(at,method='pad');jj=np.maximum(j,0);age=(at.asi8-b.index.asi8[jj])/60e9;ok=(j>=50)&(age<=2*ht)
  f[f'ht{ht}']=np.where(ok,v.to_numpy()[jj],0);f[f'htdiff{ht}']=np.where(ok,v2.to_numpy()[jj],0);f[f'htvol{ht}']=np.where(ok,vol.to_numpy()[jj],1)
 # direction-independent features plus direction as extra feature; model is separate per asset and side.
 X=pd.DataFrame(f,index=h.index).to_numpy(float);X=np.nan_to_num(X,nan=0.,posinf=0.,neginf=0.);X=np.clip(X,-30,30);k=np.flatnonzero(common);arrs=[];xs=[]
 for side in [1,-1]:
  anchor=(lo-.05*a if side==1 else hi+.05*a).to_numpy()[k];arrs.append(np.column_stack([ix[k],np.full(len(k),side),a.to_numpy()[k],anchor,np.ones(len(k))]));xs.append(X[k])
 arr=np.concatenate(arrs);X=np.concatenate(xs);idx=np.lexsort((arr[:,1],arr[:,0]));return arr[idx],X[idx]

def fit_scores(v,X,look,method):
 score=np.full(len(v),-np.inf);quarters=pd.date_range('2012-07-01','2026-10-01',freq='QS',tz='UTC');tt=v[:,0];exit1=v[:,8];exit2=v[:,18];ys=np.column_stack([np.clip(v[:,11]/v[:,14],-4,6),np.clip(v[:,21]/v[:,24],-4,6)])
 # label exits from both modeled costs must be strictly before retrain boundary.
 for q in quarters:
  a=q.value//60_000_000_000;b=(q+pd.DateOffset(months=3)).value//60_000_000_000;left=(q-pd.DateOffset(months=look)).value//60_000_000_000
  for side in [-1,1]:
   train=(tt>=left)&(exit1<a)&(exit2<a)&(v[:,2]==side);pred=(tt>=a)&(tt<b)&(v[:,2]==side)
   if train.sum()<250 or not pred.any():continue
   # maximin cost expectation; train on stressed outcome and normal separately.
   if method=='ridge':
    scaler=StandardScaler().fit(X[train]);model=Ridge(alpha=100.).fit(scaler.transform(X[train]),ys[train]);y=model.predict(scaler.transform(X[pred]));score[pred]=y.min(axis=1)
   else:
    # Cost2 normally dominates; still use both targets explicitly as mean of joint minimum outcomes.
    model=HistGradientBoostingRegressor(max_iter=35,max_leaf_nodes=7,learning_rate=.08,l2_regularization=10.,min_samples_leaf=100,early_stopping=False,random_state=42).fit(X[train],ys[train].min(axis=1));score[pred]=model.predict(X[pred])
 return score

def dedup(v,s,threshold):
 k=np.flatnonzero(s>=threshold);v=v[k];s=s[k];i=np.lexsort((v[:,1],-s,v[:,0]));v=v[i];return v[np.r_[True,v[1:,0]!=v[:-1,0]]] if len(v) else v

def main():
 st=time.monotonic();data={};prefix=[];cache={};rows=[]
 with threadpool_limits(limits=2):
  for sym in [0,1]:
   d=read(sym);t=d.index.asi8//60_000_000_000;o,h,l,c=[d[x].to_numpy() for x in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0.) if sym else np.full(len(t),.00001)
   for tf in [30,60]:
    arr,X=generate(d,tf);pre,P=generate(d[d.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')],tf);si=np.searchsorted(t,SPLIT);k=arr[:,0]<si;assert np.array_equal(arr[k],pre) and np.allclose(X[k],P,rtol=1e-9,atol=1e-10);prefix.append(dict(symbol=sym,tf=tf,rows=len(pre)));del pre,P
    for vi,vec in enumerate(VECTORS):
     v=aligned(arr,t,o,h,l,c,sp,sym,vec);keys=t[arr[:,0].astype(np.int64)]*2+(arr[:,1]>0);ks=v[:,0].astype(np.int64)*2+(v[:,2]>0);order=np.argsort(keys);pos=np.searchsorted(keys[order],ks);assert np.array_equal(keys[order[pos]],ks);xx=X[order[pos]];data[sym,tf,vi]=v
     for look,method in itertools.product([12,24],['ridge','tree']):
      score=fit_scores(v,xx,look,method);cache[sym,tf,vi,look,method]=score;print('WALK',sym,tf,vi,look,method,'scored',np.isfinite(score).sum(),round(time.monotonic()-st,1),flush=True)
   del d,o,h,l,c,sp,t
 # Each strategy predicts out of chronological sample. Select hyperparameters on 2012-15 only.
 for tf,vi,look,method,scope,thr in itertools.product([30,60],range(2),[12,24],['ridge','tree'],['eur','xau','both'],[.015,.04,.08,.12]):
  syms=[0,1] if scope=='both' else [0 if scope=='eur' else 1];v=np.concatenate([data[s,tf,vi] for s in syms]);sc=np.concatenate([cache[s,tf,vi,look,method] for s in syms]);a=dedup(v,sc,thr)
  for risk,daily in itertools.product(RISK,[2,4]):
   train=evaluate(a,risk,daily,START,SPLIT);bal=min(x['balance'] for x in train);dd=max(x['dd_proxy_pct'] for x in train);n=min(x['baskets'] for x in train);score=bal if dd<55 and n>=48 else -1;rows.append(dict(key=[tf,vi,look,method,scope,thr],risk=risk,daily=daily,train=train,score=score,train_freq=n/48))
 rows.sort(key=lambda z:(z['score']>100,z['score'],z['train_freq']),reverse=True);seen=set();selected=[]
 for z in rows:
  key=tuple(z['key']);
  if key in seen or z['score']<=100:continue
  seen.add(key);tf,vi,look,method,scope,thr=key;syms=[0,1] if scope=='both' else [0 if scope=='eur' else 1];a=dedup(np.concatenate([data[s,tf,vi] for s in syms]),np.concatenate([cache[s,tf,vi,look,method] for s in syms]),thr);z['validation']=evaluate(a,z['risk'],z['daily'],SPLIT,MID);z['phase_a']=evaluate(a,z['risk'],z['daily'],START,MID);z['full_m1']=evaluate(a,z['risk'],z['daily'],START,END);z['yearly']=[evaluate(a,z['risk'],z['daily'],T(f'{y}-01-01'),min(END,T(f'{y+1}-01-01'))) for y in range(2012,2027)];selected.append(z)
  if len(selected)>=32:break
 valid=[z for z in selected if all(x['balance']>100 and x['dd_proxy_pct']<60 for x in z['validation']+z['phase_a'])];valid.sort(key=lambda z:min(x['balance'] for x in z['phase_a']),reverse=True);chosen=valid[:3] if valid else selected[:2];profiles=[]
 for i,z in enumerate(chosen):
  tf,vi,look,method,scope,thr=z['key'];base=6000+i;syms=[0,1] if scope=='both' else [0 if scope=='eur' else 1];a=dedup(np.concatenate([data[s,tf,vi] for s in syms]),np.concatenate([cache[s,tf,vi,look,method] for s in syms]),thr);z['base']=base;z['tapes']={}
  for sym in [0,1]:
   v=a[a[:,1]==sym];b=np.zeros(len(v),dtype=DT);b['t']=v[:,0];b['symbol']=sym;b['side']=v[:,2];b['atr']=v[:,3];b['anchor']=v[:,4];b['trend']=1;p=ROOT/'native_seed'/f'base{base}_symbol{sym}.bin';b.tofile(p);z['tapes'][str(sym)]=dict(n=len(b),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
  sl,tp,hold=NATIVE[vi];seed=dict(Base=base,Sl=sl,Tp=tp,Hold=hold,Trend=0,Session=0,Risk=RISK.index(z['risk']),Universe=4,Day=1 if z['daily']==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12);profiles.append(dict(Id=f'WALK_PHASE_A_{base}',Mode='off',Year=2012,EndYear=2018,Seed=seed,GrowthRisk=12,EarlyMask=5,EarlyThreshold=1000))
 for co in [1,2]:
  p=ROOT/'native_runs'/'walk_new'/f'b{co}';p.mkdir(parents=True,exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
 report=dict(classification='WALK_FORWARD_M1_SCREEN_NOT_NATIVE',configurations=len(rows),feature_prefix=prefix,training_profitable=sum(z['score']>100 for z in rows),validated_count=len(valid),chosen=chosen,selected=selected,train=rows,method='Quarterly retraining; previous 12/24 months; outcomes must be closed in both cost cases before boundary; 2012H1 warmup; training hyperparameter selection 2012-15, reused validation 2016-18. No independent OOS.',elapsed_seconds=time.monotonic()-st);(ROOT/'walkforward_entry_results.json').write_text(json.dumps(report,indent=2));print('DONE',len(rows),len(valid),[(z['key'],[x['balance'] for x in z['phase_a']],[x['balance'] for x in z['validation']]) for z in chosen],flush=True)
if __name__=='__main__':main()
