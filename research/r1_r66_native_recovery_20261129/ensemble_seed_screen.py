"""Static ensemble selection on 2012-15 training only. 2016-18 historical validation;
not independent OOS given repeated research. Simulated M1 outcomes only.
Select module ranks from training, combine and de-duplicate entries across both assets.
"""
from smc_session_screen import build,ROOT,DT,VECTORS
from adaptive_seed_screen import simulate
from r1_seed_research import tape,pack
from seed_combo import START,SPLIT,MID
import pandas as pd,numpy as np,json,hashlib,time
st=time.monotonic();rr=json.loads((ROOT/'smc_session_results.json').read_text())['train'];raws={};tapes={};ranked={}
for sym,name in [(0,'eur_2012_2026.csv'),(1,'xau_2012_2026.csv')]:
 d=pd.read_csv(ROOT/'native_inputs'/name,usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []));d.index=pd.to_datetime(d.pop('timestamp'),utc=True);d=d[d.index<pd.Timestamp(MID,unit='m',tz='UTC')];t=d.index.asi8//60_000_000_000;raw=build(d,MID);o,h,l,c=[d[x].to_numpy() for x in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
 for vi,vec in enumerate(VECTORS):
  elig=[z for z in rr if z['sym']==sym and z['vi']==vi and z['score']>100]
  for metric in ['balance','frequency','quality']:
   if metric=='balance':key=lambda z:z['score']
   elif metric=='frequency':key=lambda z:min(v['baskets'] for v in z['train'])*(z['score']-100)**.5
   else:key=lambda z:np.log(z['score']/100)/max(30,min(v['baskets'] for v in z['train']))**.5
   a=sorted(elig,key=key,reverse=True);seen=set();chosen=[]
   for z in a:
    k=z['tf'],z['family'];
    if k in seen:continue
    seen.add(k);g=(sym,vi,*k,z['trend_mask']);chosen.append(g)
    if g not in tapes:
     x=raw[k];tr=z['trend_mask'];x=x[(x[:,4].astype(np.int64)&tr)==tr];meta=np.column_stack([t[x[:,0].astype(np.int64)],np.full(len(x),sym),x[:,1],x[:,2],x[:,3],x[:,4],np.zeros(len(x))]);v=[tape(x,t,o,h,l,c,sp,sym,*vec,co) for co in [1,2]];kk=lambda a,b:a.astype(np.int64)*2+(b>0);keys=kk(meta[:,0],meta[:,2]);keep=np.ones(len(meta),bool);inds=[]
     for u in v:
      ku=kk(u[:,0],u[:,2]);order=np.argsort(ku,kind='stable');ks=ku[order];i=np.searchsorted(ks,keys);j=np.minimum(i,len(ks)-1);keep&=(i<len(ks))&(ks[j]==keys);inds.append(order[j])
     tapes[g]=np.column_stack([meta[keep],v[0][inds[0][keep]],v[1][inds[1][keep]]])
    if len(chosen)>=12:break
   ranked[sym,vi,metric]=chosen
 del d,raw,o,h,l,c,sp,t;print('ASSET',sym,'modules',len(tapes),flush=True)
rows=[];cache={}
for vi in range(3):
 for metric in ['balance','frequency','quality']:
  for mode in ['both','eur','xau']:
   for count in [2,4,8,12]:
    g=[k for sym in ([0,1] if mode=='both' else [0] if mode=='eur' else [1]) for k in ranked[sym,vi,metric][:count]];a=np.concatenate([tapes[k] for k in g]);# chronological, stable precedence in train-only module order
    a=a[np.argsort(a[:,0],kind='stable')];a=a[np.r_[True,a[1:,0]!=a[:-1,0]]];cache[vi,metric,mode,count]=a
    for risk in [.02,.03,.04,.05]:
     for daily in [2,4]:
      z=[pack(simulate(a,co,risk,daily,START,SPLIT)) for co in [1,2]];ok=all(v['dd_proxy_pct']<60 and v['balance']>100 for v in z);freq=all(v['baskets']>=720 for v in z);score=min(v['balance'] for v in z) if ok else -1;rows.append(dict(vi=vi,metric=metric,mode=mode,count=count,risk=risk,daily=daily,train=z,score=score,freq=freq,modules=g))
rows.sort(key=lambda z:(z['score']>0 and z['freq'],z['score']),reverse=True);seen=set();final=[];profiles=[]
for z in rows:
 if z['score']<=0:continue
 k=z['vi'],z['metric'],z['mode'],z['count'];
 if k in seen:continue
 seen.add(k);a=cache[k];risk=z['risk'];daily=z['daily'];z['validation']=[pack(simulate(a,co,risk,daily,SPLIT,MID)) for co in [1,2]];z['phase_a']=[pack(simulate(a,co,risk,daily,START,MID)) for co in [1,2]];base=4000+len(final);z['base']=base;z['tapes']={}
 for sym in [0,1]:
  v=a[a[:,1]==sym];b=np.zeros(len(v),dtype=DT);b['t']=v[:,0];b['symbol']=sym;b['side']=v[:,2];b['atr']=v[:,3];b['anchor']=v[:,4];b['trend']=v[:,5];p=ROOT/'native_seed'/f'base{base}_symbol{sym}.bin';b.tofile(p);z['tapes'][str(sym)]={'signals':len(b),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 vi=z['vi'];s=dict(Base=base,Sl=vi,Tp=vi+1,Hold=vi+1,Trend=0,Session=0,Risk=[.02,.03,.04,.05].index(risk),Universe=4,Day=1 if daily==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12);profiles.append(dict(Id=f'NATIVE_ENSEMBLE_PHASE_A_{base}',Mode='off',Year=2012,EndYear=2018,Seed=s,GrowthRisk=4,EarlyMask=7,EarlyThreshold=1000,XauRisk=.6,EurRisk=.4,BtcBatchOrders=8,BtcBatchRisk=.01));final.append(z);print('FINALIST',base,k,[v['balance'] for v in z['train']],[v['balance'] for v in z['validation']],[v['balance'] for v in z['phase_a']],[v['baskets'] for v in z['phase_a']],flush=True)
 if len(final)>=4:break
for cost in [1,2]:
 p=ROOT/'native_runs'/'ensemble_phase_a'/f'b{cost}';p.mkdir(parents=True,exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
(ROOT/'ensemble_seed_screen_results.json').write_text(json.dumps(dict(classification='M1_ENSEMBLE_SCREEN_NOT_NATIVE',selection='rank families and ensemble hyperparameters solely on 2012-15 training, historical 2016-18 validation reused in prior experiments; no independent OOS',configurations=len(rows),training_eligible=sum(x['score']>0 for x in rows),training_eligible_frequency=sum(x['score']>0 and x['freq'] for x in rows),finalists=final,train=rows),indent=2));print('DONE',len(rows),time.monotonic()-st,flush=True)
