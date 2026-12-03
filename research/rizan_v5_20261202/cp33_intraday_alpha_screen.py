#!/usr/bin/env python3
"""Predeclared M15/M30 shadow-only screen. NOT native basket replay or wallet growth."""
from pathlib import Path
import itertools, hashlib, json, math
import numpy as np
import pandas as pd
from numba import njit
P=Path(__file__).resolve().parent
CUT=pd.Timestamp('2026-11-13T03:00:00Z')
START=pd.Timestamp('2019-01-01T00:00:00Z')
REFS={'XAUUSD':('xau_2012_2026.csv','defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7'), 'EURUSD':('eur_2012_2026.csv','710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5'), 'BTCUSD':('BTCUSD_M1.csv','9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51')}
M=60_000_000_000

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def load(symbol):
 n,h=REFS[symbol];p=P/'native_inputs'/n;assert sha(p)==h
 cols=['timestamp','open','high','low','close']+(['spread','buy_ok','sell_ok'] if symbol=='XAUUSD' else [])
 f=pd.read_csv(p,usecols=cols);f['timestamp']=pd.to_datetime(f.timestamp,utc=True);f=f.set_index('timestamp');assert f.index.is_monotonic_increasing and f.index.is_unique
 # Include prior warmup where available; screen entries never before START.
 f=f[(f.index>=pd.Timestamp('2018-01-01T00:00:00Z'))&(f.index<CUT)]
 assert np.isfinite(f[['open','high','low','close']].to_numpy()).all()
 return f

def aggregate(f,tf):
 x=f[['open','high','low','close']].resample(f'{tf}min',label='left',closed='left').agg({'open':'first','high':'max','low':'min','close':'last'})
 c=f.close.resample(f'{tf}min',label='left',closed='left').count();x=x[c==tf].copy();x.index=x.index+pd.Timedelta(minutes=tf)
 # Unique minute stamps and exact count prove every minute of an aligned interval exists.
 return x

def candidates(f,symbol,tf,family,look):
 q=aggregate(f,tf);h=aggregate(f,60)
 f20=h.close.ewm(span=20,adjust=False,min_periods=80).mean();f80=h.close.ewm(span=80,adjust=False,min_periods=80).mean();trend=np.sign(f20-f80)
 t=trend.reindex(q.index,method='ffill').fillna(0)
 prev=q.close.shift(1);tr=pd.concat([q.high-q.low,(q.high-prev).abs(),(q.low-prev).abs()],axis=1).max(axis=1)
 atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
 hi=q.high.shift(1).rolling(look,min_periods=look).max();lo=q.low.shift(1).rolling(look,min_periods=look).min()
 contiguous=(q.index.to_series()-q.index.to_series().shift(look))==pd.Timedelta(minutes=tf*look)
 if family=='SWEEP':
  buy=(q.low<lo)&(q.close>lo)&(q.close>q.open);sell=(q.high>hi)&(q.close<hi)&(q.close<q.open)
 else:
  e=q.close.ewm(span=20,adjust=False,min_periods=20).mean();pb=(q.low<=e).shift(1).rolling(look,min_periods=look).sum()>0;ps=(q.high>=e).shift(1).rolling(look,min_periods=look).sum()>0
  buy=(q.close>e)&(prev<=e.shift(1))&pb&(q.close>q.open);sell=(q.close<e)&(prev>=e.shift(1))&ps&(q.close<q.open)
 hours=q.index.hour;session=(hours>=(7 if symbol=='EURUSD' else 4))&(hours<(15 if symbol=='EURUSD' else 17))&(q.index.dayofweek<5)
 ok=contiguous&session&(q.index>=START)&(q.index<CUT)&(atr>0)&np.isfinite(atr)
 buy=buy&ok&(t>0);sell=sell&ok&(t<0);assert not (buy&sell).any()
 s=np.where(buy,1,np.where(sell,-1,0));idx=np.flatnonzero(s);at=q.index.asi8[idx]//M;minutes=f.index.asi8//M
 i=np.searchsorted(minutes,at);match=(i<len(minutes))&(minutes[np.minimum(i,len(minutes)-1)]==at);i=i[match];idx=idx[match]
 if symbol=='XAUUSD':
  yes=np.where(s[idx]>0,f.buy_ok.to_numpy()[i]==1,f.sell_ok.to_numpy()[i]==1);i=i[yes];idx=idx[yes]
 return i.astype(np.int64),s[idx].astype(np.int8),atr.to_numpy()[idx].astype(np.float64)

@njit(cache=False)
def simulate(times,op,hi,lo,cl,sp,idx,sides,atrs,sym,cost,stop_atr,target):
 n=len(idx);out=np.empty(n,np.float64);entries=np.empty(n,np.int64);exits=np.empty(n,np.int64);gaps=np.empty(n,np.int8);m=0;last=-1
 for k in range(n):
  i=idx[k];at=times[i]
  if at<=last:continue
  side=sides[k];price=op[i];spread=sp[i]*cost;slip=(.10 if sym==0 else .00001 if sym==1 else .0001*price)*cost;fee=(.12 if sym==0 else .00006 if sym==1 else .001*price)*cost
  entry=price+(spread if side>0 else 0)+side*slip
  d=max(atrs[k]*stop_atr,.5 if sym==0 else .0002 if sym==1 else .001*entry)
  stop=entry-side*d;tp=entry+side*d*target;deadline=min(at+180,(at//1440)*1440+1199);exit_price=0.;gap=0;exit_t=at;closed=False
  for j in range(i,len(times)):
   now=times[j];shift=sp[j]*cost if side<0 else 0.;o=op[j]+shift;l=lo[j]+shift;h=hi[j]+shift
   if j>i and now!=times[j-1]+1:
    # Conservative loss, adverse observed next open only if still in the registered same-day horizon.
    exit_price=stop
    if now<=deadline and side*(o-stop)<0:exit_price=o
    gap=1;exit_t=min(now,deadline);closed=True;break
   if side*(o-stop)<=0:exit_price=o
   elif side*(o-tp)>=0:exit_price=tp
   elif now>=deadline:exit_price=o
   elif side*((l if side>0 else h)-stop)<=0:exit_price=stop
   elif side*((h if side>0 else l)-tp)>=0:exit_price=tp
   else:continue
   exit_t=now;closed=True;break
  if not closed:exit_price=stop;gap=1;exit_t=deadline
  r=(side*(exit_price-entry)-slip-fee)/(d+slip+fee)
  out[m]=r;entries[m]=at;exits[m]=exit_t;gaps[m]=gap;m+=1;last=exit_t
 return entries[:m],exits[:m],out[:m],gaps[:m]

def summarize(e,r,g):
 ys=pd.to_datetime(e,unit='m',utc=True).year.to_numpy();result={}
 for name,mask,minn,pfmin in [('train',(ys>=2019)&(ys<=2021),60,1.15),('validation',(ys>=2022)&(ys<=2023),40,1.10),('later',ys>=2024,40,1.10)]:
  z=r[mask];n=len(z);gain=float(z[z>0].sum());loss=float(-z[z<0].sum());pf=gain/loss if loss>0 else None;mean=float(z.mean()) if n else None
  passed=n>=minn and mean is not None and mean>0 and pf is not None and pf>=pfmin and (name!='validation' or n>=72)
  result[name]={'n':n,'sum_R':float(z.sum()),'mean_R':mean,'pf':pf,'gap_losses':int(g[mask].sum()),'pass':bool(passed)}
 return result

def main():
 rows=[];total=0;inputs={}
 for sym_i,symbol in enumerate(REFS):
  f=load(symbol);ts=(f.index.asi8//M).astype(np.int64);op=f.open.to_numpy();hi=f.high.to_numpy();lo=f.low.to_numpy();cl=f.close.to_numpy();sp=f.spread.to_numpy() if sym_i==0 else np.full(len(f),.00012) if sym_i==1 else op*.001
  assert np.isfinite(sp).all() and (sp>=0).all();inputs[symbol]={'rows_with_warmup':len(f),'first':str(f.index[0]),'last':str(f.index[-1]),'sha256':REFS[symbol][1]}
  for tf,family,look in itertools.product((15,30),('SWEEP','RECLAIM'),(8,16)):
   i,s,a=candidates(f,symbol,tf,family,look)
   for stop,target in itertools.product((1.,1.5),(1.5,2.)):
    row={'symbol':symbol,'tf':tf,'family':family,'lookback':look,'stop_atr':stop,'target_R':target,'raw_signals':len(i),'costs':{}}
    for cost in (1,2):
     e,x,r,g=simulate(ts,op,hi,lo,cl,sp,i,s,a,sym_i,cost,stop,target);total+=len(r);assert np.isfinite(r).all();row['costs'][str(cost)]=summarize(e,r,g)
    row['train_pass']=all(row['costs'][str(c)]['train']['pass'] for c in (1,2));row['validation_pass']=row['train_pass'] and all(row['costs'][str(c)]['validation']['pass'] for c in (1,2));row['all_pass']=row['validation_pass'] and all(row['costs'][str(c)]['later']['pass'] for c in (1,2));rows.append(row)
  print(symbol,'complete',len([r for r in rows if r['symbol']==symbol]),'configs','total shadow trade-cost evaluations',total,flush=True)
  del f,ts,op,hi,lo,cl,sp
 assert len(rows)==96
 eligible=sorted((r for r in rows if r['all_pass']),key=lambda r:min(r['costs'][str(c)]['train']['mean_R'] for c in (1,2)),reverse=True)
 result={'classification':'Actual M1 single-position shadow screen, not Native C# basket, compounding or shared-wallet validation. Previously researched historical periods, not independent OOS. No promotion. Multiple configurations evaluated, no multiplicity correction.','inputs':inputs,'configs':len(rows),'trade_cost_evaluations':total,'train_pass':sum(r['train_pass'] for r in rows),'validation_pass':sum(r['validation_pass'] for r in rows),'all_pass':len(eligible),'eligible_ranked_by_train_only':eligible,'rows':rows}
 dest=P/'cp33_intraday_alpha_screen_actual.json';dest.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2),flush=True)
if __name__=='__main__':main()
