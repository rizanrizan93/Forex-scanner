"""New causal SMC/ICT/session entry families for Phase A. Training 2012-15 only.
Approximate price-driven M1 stop-first screening; promotion requires actual native replay.
The native tape is built exclusively from completed price bars, without labels or outcome scores.
"""
from pathlib import Path
import json,time,hashlib
import numpy as np,pandas as pd
from r1_seed_research import agg,tape,run,pack
from seed_combo import START,SPLIT,MID,END
ROOT=Path(__file__).resolve().parent;DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);assert DT.itemsize==40
VECTORS=[(.35,2.,60),(.75,3.,120),(1.25,4.,240)];TR=[0,2,4,6];RISKS=[.02,.03,.04,.05];DAYS=[2,4]

def build(d,cut):
 t=d.index.asi8//60_000_000_000;ht={};out={}
 for tf in [60,240]:
  b=agg(d,tf);b['trend']=np.sign(b.close.ewm(span=20,adjust=False).mean()-b.close.ewm(span=80,adjust=False).mean());b.index+=pd.Timedelta(minutes=tf);ht[tf]=b[['trend','count']]
 for tf in [5,15,30,60]:
  h=agg(d,tf);a=h.atr;at=h.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);hour=at.hour;common=(h['count'].to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(hour<20)&(ix<len(t))&(t[safe]==tm)&np.isfinite(a)&(a>0)&(np.arange(len(h))>=100);trend={}
  for q in [60,240]:
   z=ht[q];i=z.index.get_indexer(at,method='pad');j=np.maximum(i,0);age=(at.asi8-z.index.asi8[j])/60e9;trend[q]=np.where((i>=0)&(age>=0)&(age<=2*q)&(z['count'].to_numpy()[j]==q),z.trend.to_numpy()[j],0)
  e20=h.close.ewm(span=20,adjust=False).mean();e80=h.close.ewm(span=80,adjust=False).mean();body=h.close-h.open;cp=(h.close-h.low)/(h.high-h.low).replace(0,np.nan);vol=a.shift().rolling(60,min_periods=50).median();date=h.index.normalize();asi=(h.index.hour<7)
  # Pre-London range available only after 07 UTC. Never use today's later highs/lows.
  asia=h.loc[asi].groupby(h.index[asi].normalize()).agg({'high':'max','low':'min'});ah=pd.Series(asia.high.reindex(date).to_numpy(),index=h.index);al=pd.Series(asia.low.reindex(date).to_numpy(),index=h.index)
  prev=h.groupby(date).agg({'high':'max','low':'min'}).shift(1);ph=pd.Series(prev.high.reindex(date).to_numpy(),index=h.index);pl=pd.Series(prev.low.reindex(date).to_numpy(),index=h.index)
  def emit(name,buy,sell,window):
   rows=[]
   for side,test in [(1,buy),(-1,sell)]:
    g=common.to_numpy()&window&test.to_numpy();k=np.flatnonzero(g);anchor=h.low.to_numpy()[k]-.03*a.to_numpy()[k] if side==1 else h.high.to_numpy()[k]+.03*a.to_numpy()[k];rows.append(np.column_stack([ix[k],np.full(len(k),side),a.to_numpy()[k],anchor,1+2*(trend[60][k]==side)+4*(trend[240][k]==side)]))
   r=np.concatenate(rows);out[(tf,name)]=r[np.argsort(r[:,0],kind='stable')]
  active=(hour>=6)&(hour<17);london=(hour>=7)&(hour<12);ny=(hour>=12)&(hour<17)
  for look in [8,16,32]:
   top=h.high.shift().rolling(look).max();bot=h.low.shift().rolling(look).min()
   emit(f'sweep{look}',(h.low<bot)&(h.close>bot+.05*a)&(body>0)&(cp>.65),(h.high>top)&(h.close<top-.05*a)&(body<0)&(cp<.35),active)
   emit(f'compress_break{look}',(h.close>top+.05*a)&(body>.5*a)&(a.shift()<.85*vol),(h.close<bot-.05*a)&(body<-.5*a)&(a.shift()<.85*vol),active)
   emit(f'displace{look}',(h.close>top+.1*a)&(body>1.0*a)&(e20>e80),(h.close<bot-.1*a)&(body< -1.0*a)&(e20<e80),active)
  for k in [1.,1.5,2.]:
   emit(f'ema_revert{k}',(h.low<e20-k*a)&(h.close>h.low+.65*(h.high-h.low))&(body>0)&(a<1.5*vol),(h.high>e20+k*a)&(h.close<h.high-.65*(h.high-h.low))&(body<0)&(a<1.5*vol),active)
  emit('asia_sweep',(h.low<al)&(h.close>al+.05*a)&(body>0)&(cp>.6),(h.high>ah)&(h.close<ah-.05*a)&(body<0)&(cp<.4),london)
  emit('asia_break',(h.close>ah+.1*a)&(h.close.shift()<=ah)&(body>.4*a),(h.close<al-.1*a)&(h.close.shift()>=al)&(body<-.4*a),london)
  emit('prevday_sweep',(h.low<pl)&(h.close>pl+.05*a)&(body>0)&(cp>.6),(h.high>ph)&(h.close<ph-.05*a)&(body<0)&(cp<.4),active)
  emit('prevday_break',(h.close>ph+.1*a)&(h.close.shift()<=ph)&(body>.4*a),(h.close<pl-.1*a)&(h.close.shift()>=pl)&(body<-.4*a),active)
  emit('trend_retest',(e20>e80)&(h.low<=e20)&(h.close>e20)&(body>0)&(h.close>h.high.shift()),(e20<e80)&(h.high>=e20)&(h.close<e20)&(body<0)&(h.close<h.low.shift()),active)
  emit('ny_sweep',(h.low<h.low.shift().rolling(16).min())&(h.close>h.low.shift().rolling(16).min())&(body>0)&(cp>.65),(h.high>h.high.shift().rolling(16).max())&(h.close<h.high.shift().rolling(16).max())&(body<0)&(cp<.35),ny)
 return out

def main():
 st=time.monotonic();top=[];prefix=[];count=0;allstats=[];cache={};raws={}
 for sym,name in [(0,'eur_2012_2026.csv'),(1,'xau_2012_2026.csv')]:
  d=pd.read_csv(ROOT/'native_inputs'/name,usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []));d.index=pd.to_datetime(d.pop('timestamp'),utc=True);d=d[d.index<pd.Timestamp(MID,unit='m',tz='UTC')];t=d.index.asi8//60_000_000_000;r=build(d,MID);p=build(d[d.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')],SPLIT);si=np.searchsorted(t,SPLIT)
  for key,x in r.items():assert np.array_equal(x[x[:,0]<si],p[key]),(sym,key)
  prefix.append({'symbol':sym,'families':len(r),'signals':sum(map(len,p.values())),'passed':True});del p;raws[sym]=r
  o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.full(len(t),.00001) if sym==0 else np.maximum(d.spread.to_numpy(),0.);cands=[]
  for key,a in r.items():
   if len(a)<60:continue
   for vi,vec in enumerate(VECTORS):
    v=[tape(a,t,o,h,l,c,sp,sym,*vec,co) for co in [1,2]]
    for risk in RISKS:
     for tr in TR:
      for daily in DAYS:
       z=[pack(run(vv,risk,tr,0,daily,sym,START,SPLIT,False)) for vv in v];count+=1;score=min(x['balance'] for x in z);ok=all(x['dd_proxy_pct']<60 and x['baskets']>=48 for x in z);freq=all(x['baskets']>=720 for x in z);row={'sym':sym,'tf':key[0],'family':key[1],'vi':vi,'risk':risk,'trend_mask':tr,'daily':daily,'train':z,'score':score if ok else -1.,'training_frequency_pass':freq};cands.append(row)
   print('FAMILY',sym,key,len(a),'configs',count,flush=True)
  cands.sort(key=lambda z:(z['training_frequency_pass'] and z['score']>0,z['score']),reverse=True);allstats.extend(cands)
  seen=set()
  for row in cands:
   key=(row['tf'],row['family']);k=(*key,row['vi'])
   if k in seen or row['score']<=0:continue
   seen.add(k);a=r[key];v=[tape(a,t,o,h,l,c,sp,sym,*VECTORS[row['vi']],co) for co in [1,2]];row['holdout']=[pack(run(vv,row['risk'],row['trend_mask'],0,row['daily'],sym,SPLIT,MID,False)) for vv in v];row['phase_a']=[pack(run(vv,row['risk'],row['trend_mask'],0,row['daily'],sym,START,MID,False)) for vv in v];row['raw_times']=t[a[:,0].astype(np.int64)].tolist();row['raw']=a.tolist();top.append(row)
   if len(seen)>=8:break
  del d,o,h,l,c,sp,t,r
 # rank across instruments solely by training, select top six unique modules for C#.
 top.sort(key=lambda z:(z['training_frequency_pass'],z['score']),reverse=True);profiles=[];out=[]
 for rank,row in enumerate(top[:6]):
  base=2000+rank;sym=row['sym'];a=np.asarray(row.pop('raw'));times=np.asarray(row.pop('raw_times'),dtype=np.int64);tr=row['trend_mask'];mask=(a[:,4].astype(np.int64)&tr)==tr if tr else np.ones(len(a),bool);a=a[mask];times=times[mask];b=np.zeros(len(a),dtype=DT);b['t']=times;b['symbol']=sym;b['side']=a[:,1];b['atr']=a[:,2];b['anchor']=a[:,3];b['trend']=a[:,4];p=ROOT/'native_seed'/f'base{base}_symbol{sym}.bin';b.tofile(p);row['base']=base;row['tape_sha256']=hashlib.sha256(p.read_bytes()).hexdigest();row['signals']=len(b);vi=row['vi'];s=dict(Base=base,Sl=[0,1,2][vi],Tp=[1,2,3][vi],Hold=[1,2,3][vi],Trend=0,Session=0,Risk=RISKS.index(row['risk']),Universe=1 if sym==0 else 2,Day=1 if row['daily']==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12);profiles.append(dict(Id=f'NATIVE_SMC_PHASE_A_{base}',Mode='off',Year=2012,EndYear=2018,Seed=s,GrowthRisk=4,EarlyMask=7,EarlyThreshold=1000,XauRisk=.6,EurRisk=.4,BtcBatchOrders=8,BtcBatchRisk=.01));out.append(row);print('FINALIST',base,sym,row['tf'],row['family'],row['score'],[x['balance'] for x in row['holdout']],[x['balance'] for x in row['phase_a']],flush=True)
 p=ROOT/'native_runs'/'smc_b1';p.mkdir(exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2));(ROOT/'smc_session_results.json').write_text(json.dumps(dict(classification='SMC_SESSION_M1_SCREEN_NOT_NATIVE',configurations=count,cost_scenarios=2,prefix_checks=prefix,vectors=VECTORS,finalists=out,train=allstats),indent=2));print('DONE',count,round(time.monotonic()-st,1),flush=True)
if __name__=='__main__':main()
