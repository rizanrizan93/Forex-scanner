"""Regime-conditioned, complementary entry screen; price-only, causal closed candles.
Train 2012-15, reused validation 2016-18, full data until 2026-11-13. No live trading.
Native seed format 40 bytes. M1 screening uses conservative approximated costs and excursion DD.
"""
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib,itertools,time
from numba import njit
from r1_seed_research import agg,tape,run,pack
from adaptive_seed_screen import simulate
from smc_session_screen import DT
ROOT=Path(__file__).resolve().parent
T=lambda d:pd.Timestamp(d,tz='UTC').value//60_000_000_000
START,SPLIT,MID,END=map(T,['2012-01-01','2016-01-01','2019-01-01','2026-11-13 03:00'])
VEC=[(.35,1.5,60),(.75,2.,120),(1.25,3.,240),(1.25,4.,240)]
NATIVE_VECTORS=[(0,0,1),(1,1,2),(2,2,3),(2,3,3)]
RISK=[.02,.03,.04,.05]

def build(d,cut):
 t=d.index.asi8//60_000_000_000;out={};ht=agg(d,240);f=ht.close.ewm(span=20,adjust=False).mean();s=ht.close.ewm(span=80,adjust=False).mean();ht['direction']=np.sign(f-s);ht['strength']=(f-s).abs()/ht.atr;ht['vrel']=ht.atr/ht.atr.shift().rolling(60,min_periods=45).median();ht.index+=pd.Timedelta(hours=4)
 for tf in [15,30,60,120]:
  h=agg(d,tf);at=h.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);hi=h.high;lo=h.low;cl=h.close;op=h.open;a=h.atr;body=cl-op;cp=(cl-lo)/(hi-lo).replace(0,np.nan);fast=cl.ewm(span=12,adjust=False).mean();slow=cl.ewm(span=48,adjust=False).mean();up=fast>slow;dn=fast<slow;atrrel=a/a.shift().rolling(80,min_periods=60).median();delta=cl.diff();rs=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()/(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean();rsi=100-100/(1+rs);j=ht.index.get_indexer(at,method='pad');jj=np.maximum(j,0);age=(at.asi8-ht.index.asi8[jj])/60e9;valid=(j>=80)&(age<=480)&(ht['count'].to_numpy()[jj]==240);trend=ht.direction.to_numpy()[jj];strength=ht.strength.to_numpy()[jj];vol=ht.vrel.to_numpy()[jj];common=(h['count'].to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<18)&(ix<len(t))&(t[safe]==tm)&valid&np.isfinite(strength)&np.isfinite(vol)&(a.to_numpy()>0)&(np.arange(len(h))>=160)
  def emit(name,buy,sell,reg=None):
   rows=[]
   for side,test in [(1,buy),(-1,sell)]:
    g=common&test.to_numpy();g&=reg(side) if reg else True;k=np.flatnonzero(g);anchor=(lo-.05*a if side==1 else hi+.05*a).to_numpy()[k];rows.append(np.column_stack([ix[k],np.full(len(k),side),a.to_numpy()[k],anchor,np.full(len(k),1)]))
   r=np.concatenate(rows);out[(tf,name)]=r[np.argsort(r[:,0],kind='stable')]
  trending=lambda side:(trend==side)&(strength>.7)&(vol<2.2)
  ranging=lambda side:(strength<1.0)&(vol<1.5)
  for lb in [12,32]:
   top=hi.shift().rolling(lb).max();bot=lo.shift().rolling(lb).min();mid=(top+bot)/2
   emit(f'channel_retest{lb}',(cl>top)&(cl.shift()<=top.shift())&(cp>.7)&(atrrel<1.25),(cl<bot)&(cl.shift()>=bot.shift())&(cp<.3)&(atrrel<1.25),trending)
   emit(f'failed_break{lb}',(lo<bot)&(cl>bot)&(cp>.75)&(body>0),(hi>top)&(cl<top)&(cp<.25)&(body<0),ranging)
   emit(f'trend_reclaim{lb}',(lo<mid)&(cl>mid)&(body>.3*a)&up,(hi>mid)&(cl<mid)&(body<-.3*a)&dn,trending)
  emit('rsi_reversal',(rsi.shift()<30)&(rsi>=30)&(body>0)&(cp>.6),(rsi.shift()>70)&(rsi<=70)&(body<0)&(cp<.4),ranging)
  emit('trend_rsi_pullback',(rsi.shift()<45)&(rsi>=45)&(cl>fast)&up,(rsi.shift()>55)&(rsi<=55)&(cl<fast)&dn,trending)
  emit('inside_break',(hi.shift()<hi.shift(2))&(lo.shift()>lo.shift(2))&(cl>hi.shift(2))&(cp>.6),(hi.shift()<hi.shift(2))&(lo.shift()>lo.shift(2))&(cl<lo.shift(2))&(cp<.4),trending)
  emit('vol_expansion',(atrrel.shift()<.8)&(body>.8*a)&(cl>hi.shift())&(cp>.7),(atrrel.shift()<.8)&(body<-.8*a)&(cl<lo.shift())&(cp<.3),trending)
  emit('range_bollinger',(lo<slow-1.7*a)&(cl>slow-1.5*a)&(cp>.7),(hi>slow+1.7*a)&(cl<slow+1.5*a)&(cp<.3),ranging)
  emit('h4_trend_engulf',(cl>op)&(op<=cl.shift())&(cl>=op.shift())&(body>.5*a)&(cl>fast),(cl<op)&(op>=cl.shift())&(cl<=op.shift())&(body<-.5*a)&(cl<fast),trending)
 return out

def read(sym):
 name=['eur_2012_2026.csv','xau_2012_2026.csv'][sym];d=pd.read_csv(ROOT/'native_inputs'/name,usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []));d.index=pd.to_datetime(d.pop('timestamp'),utc=True);return d

def aligned(a,t,o,h,l,c,sp,sym,vec):
 meta=np.column_stack([t[a[:,0].astype(np.int64)],np.full(len(a),sym),a[:,1],a[:,2],a[:,3],a[:,4],np.zeros(len(a))]);v=[tape(a,t,o,h,l,c,sp,sym,*vec,co) for co in [1,2]];keys=meta[:,0].astype(np.int64)*2+(meta[:,2]>0);keep=np.ones(len(meta),bool);inds=[]
 for u in v:
  if not len(u):return np.empty((0,27))
  ku=u[:,0].astype(np.int64)*2+(u[:,2]>0);order=np.argsort(ku,kind='stable');ks=ku[order];i=np.searchsorted(ks,keys);j=np.minimum(i,len(ks)-1);keep&=(i<len(ks))&(ks[j]==keys);inds.append(order[j])
 return np.column_stack([meta[keep],v[0][inds[0][keep]],v[1][inds[1][keep]]])

def evaluate(a,risk,daily,b,e):return [pack(simulate(a,co,risk,daily,b,e)) for co in [1,2]]
def rank(z):
 v=z['train'];score=min(x['balance'] for x in v);dd=max(x['dd_proxy_pct'] for x in v);freq=min(x['baskets'] for x in v);return (dd<55 and score>100,score if dd<55 else -1,freq)

def main():
 st=time.monotonic();rows=[];tapes={};prefix=[];data_meta={}
 for sym in [0,1]:
  d=read(sym);early=d[d.index<pd.Timestamp(MID,unit='m',tz='UTC')];t=early.index.asi8//60_000_000_000;raw=build(early,MID);pre=build(early[early.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')],SPLIT);si=np.searchsorted(t,SPLIT)
  for k,v in raw.items():assert np.array_equal(v[v[:,0]<si],pre[k]),(sym,k)
  prefix.append(dict(sym=sym,signals=sum(map(len,pre.values())),families=len(pre)));del pre
  o,h,l,c=[early[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(early.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
  for k,a in raw.items():
   if len(a)<60:continue
   for vi,vec in enumerate(VEC):
    v=aligned(a,t,o,h,l,c,sp,sym,vec);key=(sym,vi,*k);tapes[key]=v
    for risk,daily in itertools.product(RISK,[2,4]):
     z=evaluate(v,risk,daily,START,SPLIT);rows.append(dict(key=key,risk=risk,daily=daily,train=z))
  data_meta[str(sym)]=dict(rows=len(early),first=str(early.index[0]),last=str(early.index[-1]));del d,early,raw,o,h,l,c,sp,t;print('SCREEN',sym,len(rows),time.monotonic()-st,flush=True)
 rows.sort(key=rank,reverse=True);selected=[];seen=set()
 for z in rows:
  key=tuple(z['key']);
  if not rank(z)[0] or key in seen:continue
  seen.add(key);selected.append(z)
  if len(selected)>=20:break
 # Combine distinct training-winning modules with same exit vector. Choose ranking solely on 2012-15.
 ensembles=[];cache={}
 for vi in range(len(VEC)):
  candidates=[];seen=set()
  for z in rows:
   k=tuple(z['key']);
   if k[1]!=vi or not rank(z)[0] or k in seen:continue
   seen.add(k);candidates.append(k)
  for n in [2,3,5,8]:
   if len(candidates)<n:continue
   keys=candidates[:n];a=np.concatenate([tapes[k] for k in keys]);a=a[np.argsort(a[:,0],kind='stable')];a=a[np.r_[True,a[1:,0]!=a[:-1,0]]];cache[vi,n]=a
   for risk,daily in itertools.product(RISK,[2,4]):ensembles.append(dict(key=('ensemble',vi,n),modules=keys,risk=risk,daily=daily,train=evaluate(a,risk,daily,START,SPLIT)))
 ensembles.sort(key=rank,reverse=True);seen=set()
 for z in ensembles:
  k=tuple(z['key']);
  if not rank(z)[0] or k in seen:continue
  seen.add(k);selected.append(z)
  if len(seen)>=6:break
 for z in selected:
  k=tuple(z['key']);v=cache[k[1:]] if k[0]=='ensemble' else tapes[k];z['validation']=evaluate(v,z['risk'],z['daily'],SPLIT,MID);z['phase_a']=evaluate(v,z['risk'],z['daily'],START,MID);z['yearly']=[evaluate(v,z['risk'],z['daily'],T(f'{y}-01-01'),T(f'{y+1}-01-01')) for y in range(2012,2019)]
 # Pre-declared gate: both costs profit on validation and phase A, DD<60. Candidate selection reused history, not untouched OOS.
 valid=[z for z in selected if all(x['balance']>100 and x['dd_proxy_pct']<60 for x in z['validation']+z['phase_a'])];valid.sort(key=lambda z:(min(x['balance'] for x in z['phase_a']),min(x['baskets'] for x in z['phase_a'])),reverse=True)
 chosen=valid[:4] if valid else selected[:2];print('VALID',len(valid),'top',[(z['key'],[x['balance'] for x in z['phase_a']],[x['balance'] for x in z['validation']]) for z in chosen],flush=True)
 # Generate full-period tapes only from chosen modules' causal features (no P&L or future score stored).
 profiles=[];out=ROOT/'native_seed';out.mkdir(exist_ok=True);fullraw={}
 for sym in [0,1]:
  d=read(sym);t=d.index.asi8//60_000_000_000;raw=build(d,END)
  for z in chosen:
   k=tuple(z['key']);keys=z.get('modules',[k]);parts=[]
   for key in keys:
    if key[0]!=sym:continue
    a=raw[tuple(key[2:])];b=np.zeros(len(a),dtype=DT);b['t']=t[a[:,0].astype(np.int64)];b['symbol']=sym;b['side']=a[:,1];b['atr']=a[:,2];b['anchor']=a[:,3];b['trend']=1;parts.append(b)
   b=np.concatenate(parts) if parts else np.empty(0,dtype=DT);b=b[np.argsort(b['t'],kind='stable')];b=b[np.r_[True,b['t'][1:]!=b['t'][:-1]]] if len(b) else b;fullraw[(tuple(z['key']),sym)]=b
  del d,raw,t
 for i,z in enumerate(chosen):
  base=5000+i;k=tuple(z['key']);vi=k[1];z['base']=base;z['tapes']={}
  for sym in [0,1]:
   b=fullraw[k,sym];p=out/f'base{base}_symbol{sym}.bin';b.tofile(p);z['tapes'][str(sym)]={'signals':len(b),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
  sl,tp,hold=NATIVE_VECTORS[vi];seed=dict(Base=base,Sl=sl,Tp=tp,Hold=hold,Trend=0,Session=0,Risk=RISK.index(z['risk']),Universe=4,Day=1 if z['daily']==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12);profiles.append(dict(Id=f'REGIME_PHASE_A_{base}',Mode='off',Year=2012,EndYear=2018,Seed=seed,GrowthRisk=12,EarlyMask=5,EarlyThreshold=1000))
 for co in [1,2]:
  p=ROOT/'native_runs'/'regime_new'/f'b{co}';p.mkdir(parents=True,exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
 result=dict(classification='M1_SCREEN_NOT_NATIVE',configurations=len(rows)+len(ensembles),single_configs=len(rows),ensemble_configs=len(ensembles),prefix=prefix,data=data_meta,validated_count=len(valid),chosen=chosen,selected=selected,train=rows+ensembles,selection='2012-15 training; reused 2016-18 validation; no independent OOS. Native candidate tape built from causal features, per-symbol dedup, differs from cross-symbol dedup in screen; native test required.',elapsed_seconds=time.monotonic()-st);(ROOT/'regime_expansion_results.json').write_text(json.dumps(result,indent=2));print('DONE',len(rows)+len(ensembles),time.monotonic()-st,flush=True)
if __name__=='__main__':main()
