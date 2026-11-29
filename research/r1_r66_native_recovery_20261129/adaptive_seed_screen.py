"""Causal adaptive seed-tape ranking for native SeedController. No live orders.
Select hyperparameters on 2012-15 only. Outcomes enter the selector strictly after exit.
Candidate-level virtual returns are M1 stop-first approximations, not C# receipts.
Native tapes contain only time, symbol, side, ATR and anchor (not future returns).
"""
from pathlib import Path
import json,hashlib,time
import numpy as np,pandas as pd
from numba import njit
from r1_seed_research import tape,pack
from seed_combo import START,SPLIT,MID,END
ROOT=Path(__file__).resolve().parent;DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);assert DT.itemsize==40
BASES=[i for i in range(36) if i%2];LOOKS=[90,180,365];VEC=(1.25,4.,240)

def stats(v,times,side,look):
 # Side-stratified completed virtual returns, use only exits < decision minute.
 a=v[v[:,2]==side];ix=np.argsort(a[:,1],kind='stable');a=a[ix];r=np.clip(a[:,4]/a[:,7],-5.,10.);ends=a[:,1];cs=np.r_[0.,np.cumsum(r)];sq=np.r_[0.,np.cumsum(r*r)];hi=np.searchsorted(ends,times,side='left');lo=np.searchsorted(ends,times-look*1440,side='left');n=hi-lo;mean=(cs[hi]-cs[lo])/np.maximum(n,1);var=np.maximum(0.,(sq[hi]-sq[lo])/np.maximum(n,1)-mean**2);return mean-.5*np.sqrt(var/np.maximum(n,1)),n

def build_one(sym,d,cut):
 t=d.index.asi8//60_000_000_000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.full(len(t),.00001) if sym==0 else np.maximum(d.spread.to_numpy(),0.);allr=[]
 for b in BASES:
  raw=np.fromfile(ROOT/'native_seed'/f'base{b}_symbol{sym}.bin',dtype=DT);raw=raw[(raw['t']>=START)&(raw['t']<cut)];i=np.searchsorted(t,raw['t']);safe=np.minimum(i,len(t)-1);valid=(i<len(t))&(t[safe]==raw['t']);raw=raw[valid];i=i[valid];arr=np.column_stack([i,raw['side'],raw['atr'],raw['anchor'],raw['trend']]);v=[tape(arr,t,o,h,l,c,sp,sym,*VEC,co) for co in [1,2]]
  # Align by timestamp and side. Candidate availability is decided by entry-time checks only.
  key=lambda ts,ss:ts.astype(np.int64)*2+(ss>0)
  keys=key(raw['t'],raw['side']);keep=np.ones(len(raw),bool);idx=[]
  for u in v:
   k=key(u[:,0],u[:,2]);order=np.argsort(k,kind='stable');kk=k[order];j=np.searchsorted(kk,keys);js=np.minimum(j,len(kk)-1);good=(j<len(kk))&(kk[js]==keys);keep&=good;idx.append(order[js])
  raw=raw[keep];keys=keys[keep];u=[v[j][idx[j][keep]] for j in range(2)];scores=[]
  for look in LOOKS:
   z=np.zeros((len(raw),2));z[:,0]=-np.inf
   for side in [-1,1]:
    k=raw['side']==side;res=[stats(vv,raw['t'][k],side,look) for vv in v];z[k,0]=np.minimum(res[0][0],res[1][0]);z[k,1]=np.minimum(res[0][1],res[1][1]);
   scores.append(z)
  # metadata [t,sym,side,ATR,anchor,trend,base] + both shadow trade outcomes and score arrays.
  m=np.column_stack([raw['t'],np.full(len(raw),sym),raw['side'],raw['atr'],raw['anchor'],raw['trend'],np.full(len(raw),b)]);allr.append(np.column_stack([m,u[0],u[1],*scores]));print('BASE',sym,b,len(raw),flush=True)
 return np.concatenate(allr)

@njit
def simulate(a,co,risk,daily,begin,end):
 bal=100.;peak=100.;dd=0.;busy=-1;day=-1;count=0;n=0;wins=0;gain=0.;loss=0.;skip=0;minbal=100.;day125=-1.
 off=7+(co-1)*10
 for row in a:
  t=row[0];sym=int(row[1]);x=row[off+1];p=row[off+4];lo=row[off+5];hi=row[off+6];per=row[off+7];entry=row[off+8];ec=row[off+9]
  if t<begin or t>=end or x>=end or t<=busy:continue
  if int(t)//1440!=day:day=int(t)//1440;count=0
  if count>=daily:continue
  if dd>=.60:break
  step=1000. if sym==0 else 1.;cap=2e6 if sym==0 else 2000.
  q=np.floor(min(bal*risk/(per+risk*ec),bal*.5/(entry/200+.5*ec),cap)/step)*step
  if q<step:skip+=1;continue
  # conservative excursion proxy: intratrade peak followed by adverse excursion.
  peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);v=q*p;bal+=v;peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=x+(60 if v<0 else 5);n+=1;count+=1;wins+=v>0;gain+=max(v,0.);loss+=max(-v,0.);minbal=min(minbal,bal)
  if day125<0 and bal>=125:day125=(x-begin)/1440
  if bal<=0:break
 return bal,dd*100,n,wins,gain,loss,skip,day125,minbal

def select(rows,li,nmin,edge):
 score=rows[:,27+2*li];n=rows[:,28+2*li];x=rows[(n>=nmin)&(score>=edge)];score=x[:,27+2*li]
 # At any time pick highest causal score across symbols and bases, tie by symbol/base/side.
 x=x[np.lexsort((x[:,2],x[:,6],x[:,1],-score,x[:,0]))];keep=np.r_[True,x[1:,0]!=x[:-1,0]] if len(x) else np.zeros(0,bool);return x[keep]

def main():
 st=time.monotonic();parts=[];prefix=[]
 for sym,name in [(0,'eur_2012_2026.csv'),(1,'xau_2012_2026.csv')]:
  cols=['timestamp','open','high','low','close']+(['spread'] if sym==1 else []);d=pd.read_csv(ROOT/'native_inputs'/name,usecols=cols);d.index=pd.to_datetime(d.pop('timestamp'),utc=True);a=build_one(sym,d,END);p=build_one(sym,d[d.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')],SPLIT)
  # Exclude terminal-only virtual outcome columns; compare causal score and count vectors.
  full=a[a[:,0]<SPLIT];assert full.shape==p.shape and np.allclose(full[:,:7],p[:,:7],rtol=0,atol=0) and np.allclose(full[:,27:],p[:,27:],rtol=1e-7,atol=1e-8),sym;prefix.append({'symbol':sym,'signals':len(p),'passed':True});parts.append(a);del d,p,full;print('PREFIX_PASS',sym,len(a),flush=True)
 rows=np.concatenate(parts);candidates=[];cache={}
 for li,look in enumerate(LOOKS):
  for nmin in [20,40,80]:
   for edge in [.02,.08,.15]:
    a=select(rows,li,nmin,edge);cache[li,nmin,edge]=a
    for risk in [.02,.03,.04,.05]:
     for daily in [2,4]:
      r=[pack(simulate(a,co,risk,daily,START,SPLIT)) for co in [1,2]]
      robust=min(x['balance'] for x in r);passed=all(x['dd_proxy_pct']<60 and x['baskets']>=48 for x in r);score=robust if passed else -1.
      candidates.append({'look':look,'li':li,'nmin':nmin,'edge':edge,'risk':risk,'daily':daily,'train':r,'rank_score':score})
 candidates.sort(key=lambda x:x['rank_score'],reverse=True);out=[];seen=set();profiles=[]
 for c in candidates:
  k=(c['li'],c['nmin'],c['edge']);
  if k in seen or c['rank_score']<0:continue
  seen.add(k);a=cache[k];c['holdout']=[pack(simulate(a,co,c['risk'],c['daily'],SPLIT,MID)) for co in [1,2]];c['phase_a']=[pack(simulate(a,co,c['risk'],c['daily'],START,MID)) for co in [1,2]];c['full_seed_only']=[pack(simulate(a,co,c['risk'],c['daily'],START,END)) for co in [1,2]];base=1000+len(out);c['base']=base;c['signals']=len(a);c['tape_sha256']={}
  for sym in [0,1]:
   v=a[a[:,1]==sym];b=np.zeros(len(v),dtype=DT);b['t']=v[:,0];b['symbol']=sym;b['side']=v[:,2];b['atr']=v[:,3];b['anchor']=v[:,4];b['trend']=v[:,5];p=ROOT/'native_seed'/f'base{base}_symbol{sym}.bin';b.tofile(p);c['tape_sha256'][str(sym)]=hashlib.sha256(p.read_bytes()).hexdigest()
  s=dict(Base=base,Sl=2,Tp=3,Hold=3,Trend=0,Session=0,Risk=[.02,.03,.04,.05].index(c['risk']),Universe=4,Day=1 if c['daily']==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12);profiles.append(dict(Id=f'NATIVE_ADAPT_SEED_{base}',Mode='off',Year=2012,EndYear=2018,Seed=s,GrowthRisk=4,EarlyMask=7,EarlyThreshold=1000,XauRisk=.6,EurRisk=.4,BtcBatchOrders=8,BtcBatchRisk=.01));out.append(c);print('FINALIST',base,c['look'],c['nmin'],c['edge'],c['risk'],c['daily'],c['rank_score'],[x['balance'] for x in c['holdout']],[x['balance'] for x in c['phase_a']],flush=True)
  if len(out)>=4:break
 (ROOT/'adaptive_seed_screen_results.json').write_text(json.dumps(dict(classification='CAUSAL_ADAPTIVE_SEED_M1_SCREEN_NOT_NATIVE',method='virtual cost1/2 outcomes strictly after exits; trailing side-specific LCB, max score per time; training 2012-15, untouched 2016-18 selection; 2019+ historical retest; proxy DD',prefix_checks=prefix,configurations=len(candidates),finalists=out,train=candidates),indent=2));p=ROOT/'native_runs'/'adapt_seed_b1';p.mkdir(exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2));print('DONE',round(time.monotonic()-st,1),flush=True)
if __name__=='__main__':main()
