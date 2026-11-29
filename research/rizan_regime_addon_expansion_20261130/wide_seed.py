"""Extended targets / holding periods supported by archived native SeedController.
M1 proxy screening, both costs, 2012-15 selection with per-year robustness penalty.
New tapes only; original SMC baseline preserved. Prior validation is not independent OOS.
"""
from regime_expansion import ROOT,DT,T,START,SPLIT,MID,END,read,aligned,evaluate,build as regime_build
from smc_session_screen import build as smc_build
from r1_seed_research import tape,run,pack
import numpy as np,pandas as pd,json,hashlib,itertools,time
VECS=[(.75,5.,480),(1.25,5.,480),(1.25,8.,480),(.35,5.,480),(.75,4.,480),(1.25,4.,480)]
NATIVE=[(1,4,4),(2,4,4),(2,5,4),(0,4,4),(1,3,4),(2,3,4)]
RISKS=[.02,.03,.04,.05]

def generate(d,cut):
 a={('smc',*k):v for k,v in smc_build(d,cut).items() if k[0]>=15};a.update({('regime',*k):v for k,v in regime_build(d,cut).items()});return a

def main():
 start=time.monotonic();rows=[];selected=[];prefix=[];profiles=[];chosen=[]
 for sym in [0,1]:
  d=read(sym);early=d[d.index<pd.Timestamp(MID,unit='m',tz='UTC')];raw=generate(early,MID);pre=generate(early[early.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')],SPLIT);t=early.index.asi8//60_000_000_000;si=np.searchsorted(t,SPLIT)
  for k,v in raw.items():assert np.array_equal(v[v[:,0]<si],pre[k]),(sym,k)
  prefix.append({'sym':sym,'families':len(raw),'signals':sum(map(len,pre.values()))});del pre
  o,h,l,c=[early[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(early.spread.to_numpy(),0) if sym else np.full(len(t),.00001);sr=[]
  for k,a in raw.items():
   if len(a)<50:continue
   for vi,vec in enumerate(VECS):
    v=[tape(a,t,o,h,l,c,sp,sym,*vec,co) for co in [1,2]]
    for risk,tr,side,daily in itertools.product([.03,.05],[0,2,4,6] if k[0]=='smc' else [0],[0,1,-1],[2,4]):
     z=[pack(run(vv,risk,tr,side,daily,sym,START,SPLIT,False)) for vv in v];score=min(x['balance'] for x in z);dd=max(x['dd_proxy_pct'] for x in z);n=min(x['baskets'] for x in z)
     if score>100 and dd<55 and n>=48:
      yearly=[[pack(run(vv,risk,tr,side,daily,sym,T(f'{y}-01-01'),T(f'{y+1}-01-01'),False)) for vv in v] for y in range(2012,2016)];annual=[min(x['balance'] for x in yy) for yy in yearly];rob=score*(min(annual)/100)**2*(sum(b>100 for b in annual)/4)**2
     else:rob=-1.;annual=[]
     sr.append(dict(sym=sym,key=k,vi=vi,risk=risk,tr=tr,side=side,daily=daily,train=z,annual_train_min=annual,score=rob))
  sr.sort(key=lambda x:x['score'],reverse=True);rows.extend(sr);seen=set()
  for z in sr:
   key=tuple(z['key']);dedup=(key,z['vi'],z['side'])
   if z['score']<0 or dedup in seen:continue
   seen.add(dedup);v=[tape(raw[key],t,o,h,l,c,sp,sym,*VECS[z['vi']],co) for co in [1,2]];z['validation']=[pack(run(vv,z['risk'],z['tr'],z['side'],z['daily'],sym,SPLIT,MID,False)) for vv in v];z['phase_a']=[pack(run(vv,z['risk'],z['tr'],z['side'],z['daily'],sym,START,MID,False)) for vv in v];selected.append(z)
   if len(seen)>=24:break
  print('WIDE',sym,len(sr),len(seen),round(time.monotonic()-start,1),flush=True);del d,early,raw,o,h,l,c,sp,t
 valid=[z for z in selected if all(x['balance']>100 and x['dd_proxy_pct']<60 for x in z['phase_a']+z['validation'])];valid.sort(key=lambda z:min(x['balance'] for x in z['phase_a']),reverse=True);chosen=valid[:4];print('WIDE_VALID',len(valid),[(z['key'],[x['balance'] for x in z['phase_a']],[x['balance'] for x in z['validation']]) for z in chosen],flush=True)
 for sym in [0,1]:
  cs=[z for z in chosen if z['sym']==sym]
  if not cs:continue
  d=read(sym);raw=generate(d,END);t=d.index.asi8//60_000_000_000
  for z in cs:
   base=7000+len(profiles);a=raw[tuple(z['key'])];m=(a[:,4].astype(np.int64)&z['tr'])==z['tr'];m&=(a[:,1]==z['side']) if z['side'] else True;a=a[m];b=np.zeros(len(a),dtype=DT);b['t']=t[a[:,0].astype(np.int64)];b['symbol']=sym;b['side']=a[:,1];b['atr']=a[:,2];b['anchor']=a[:,3];b['trend']=a[:,4];p=ROOT/'native_seed'/f'base{base}_symbol{sym}.bin';b.tofile(p);z['base']=base;z['tape_sha256']=hashlib.sha256(p.read_bytes()).hexdigest();sl,tp,hold=NATIVE[z['vi']];s=dict(Base=base,Sl=sl,Tp=tp,Hold=hold,Trend=0,Session=0,Risk=RISKS.index(z['risk']),Universe=1 if sym==0 else 2,Day=1 if z['daily']==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12);profiles.append(dict(Id=f'WIDE_PHASE_A_{base}',Mode='off',Year=2012,EndYear=2018,Seed=s,GrowthRisk=12,EarlyMask=5,EarlyThreshold=1000))
  del d,raw,t
 for co in [1,2]:
  p=ROOT/'native_runs'/'wide_new'/f'b{co}';p.mkdir(parents=True,exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
 r=dict(classification='M1_SCREEN_ONLY',configurations=len(rows),validated_count=len(valid),prefix=prefix,chosen=chosen,selected=selected,train=rows,elapsed_seconds=time.monotonic()-start,method='Annual minimum balance penalty and profitable year count using 2012-15 only; selection 2016-18 already reused, not independent OOS; 480m horizon, 5R/8R target; modeled M1 costs');(ROOT/'wide_seed_results.json').write_text(json.dumps(r,indent=2));print('WIDE_DONE',len(rows),len(valid),time.monotonic()-start,flush=True)
if __name__=='__main__':main()
