#!/usr/bin/env python3
"""CP33F prereg ec63c9d8: real M1 shadow screen, NOT native shared-wallet replay."""
import pathlib,hashlib,json,itertools,math,gc
import numpy as np,pandas as pd
from numba import njit
P=pathlib.Path('.');M=60_000_000_000
REFS={'XAUUSD':('xau_2012_2026.csv','defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7'),'EURUSD':('eur_2012_2026.csv','710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5'),'BTCUSD':('BTCUSD_M1.csv','9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51')}
START=pd.Timestamp('2019-01-01T00:00Z');CUT=pd.Timestamp('2026-11-13T03:00Z')
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def load(sym):
 n,h=REFS[sym];p=P/'native_inputs'/n;assert sha(p)==h
 cols=['timestamp','open','high','low','close']+(['spread','buy_ok','sell_ok'] if sym=='XAUUSD' else [])
 data=[]
 for f in pd.read_csv(p,usecols=cols,chunksize=300000):
  f=f[(f.timestamp>='2018-01-01')&(f.timestamp<'2026-11-13 03:00:00')]
  if len(f):data.append(f)
 f=pd.concat(data,ignore_index=True);f.timestamp=pd.to_datetime(f.timestamp,utc=True);f=f.set_index('timestamp');assert f.index.is_unique and f.index.is_monotonic_increasing;return f

def aggregate(f,tf):
 g=f[['open','high','low','close']].resample(f'{tf}min',label='left',closed='left');q=g.agg({'open':'first','high':'max','low':'min','close':'last'});q=q[g.close.count()==tf].copy();q.index=q.index+pd.Timedelta(minutes=tf);return q

def signals(f,sym,tf,look):
 q=aggregate(f,tf);h=aggregate(f,240 if tf==60 else 720)
 ema20=h.close.ewm(span=20,adjust=False,min_periods=80).mean();ema80=h.close.ewm(span=80,adjust=False,min_periods=80).mean();trend=np.sign(ema20-ema80).reindex(q.index,method='ffill').fillna(0)
 prev=q.close.shift(1);tr=pd.concat([q.high-q.low,(q.high-prev).abs(),(q.low-prev).abs()],axis=1).max(axis=1);atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
 hi=q.high.shift(1).rolling(look,min_periods=look).max();lo=q.low.shift(1).rolling(look,min_periods=look).min();ok=(q.index>=START)&(q.index<CUT)&(atr>0)&np.isfinite(atr)
 if sym!='BTCUSD':ok=ok&(q.index.dayofweek<5)
 buy=ok&(q.close>hi)&(trend>0);sell=ok&(q.close<lo)&(trend<0);assert not (buy&sell).any()
 s=np.where(buy,1,np.where(sell,-1,0));idx=np.flatnonzero(s);at=q.index.asi8[idx]//M;minutes=f.index.asi8//M;i=np.searchsorted(minutes,at);match=(i<len(minutes))&(minutes[np.minimum(i,len(minutes)-1)]==at);i=i[match];idx=idx[match]
 if sym=='XAUUSD':
  yes=np.where(s[idx]>0,f.buy_ok.to_numpy()[i]==1,f.sell_ok.to_numpy()[i]==1);i=i[yes];idx=idx[yes]
 return i.astype(np.int64),s[idx].astype(np.int8),atr.to_numpy()[idx].astype(np.float64)

@njit(cache=True)
def simulate(ts,op,hi,lo,sp,idx,sides,atrs,sym,cost,stop_atr,target,holding):
 n=len(idx);rs=np.empty(n);en=np.empty(n,np.int64);ex=np.empty(n,np.int64);m=0;last=-1
 for k in range(n):
  i=idx[k];at=ts[i]
  if at<=last:continue
  side=sides[k];price=op[i];spread=sp[i]*cost;slip=(.10 if sym==0 else .00001 if sym==1 else .0001*price)*cost;fee=(.12 if sym==0 else .00006 if sym==1 else .001*price)*cost
  entry=price+(spread if side>0 else 0)+side*slip;d=max(atrs[k]*stop_atr,.5 if sym==0 else .0002 if sym==1 else .001*entry);stop=entry-side*d;tp=entry+side*d*target;deadline=at+holding*60;closed=False;exit_price=0.;exit_t=at
  for j in range(i,len(ts)):
   now=ts[j];shift=sp[j]*cost if side<0 else 0.;o=op[j]+shift;l=lo[j]+shift;h=hi[j]+shift
   if side*(o-stop)<=0:exit_price=o
   elif side*(o-tp)>=0:exit_price=tp
   elif now>=deadline:exit_price=o
   elif side*((l if side>0 else h)-stop)<=0:exit_price=stop
   elif side*((h if side>0 else l)-tp)>=0:exit_price=tp
   else:continue
   exit_t=now;closed=True;break
  if not closed:break # unresolved terminal position prevents any later entry
  rs[m]=(side*(exit_price-entry)-slip-fee)/(d+slip+fee);en[m]=at;ex[m]=exit_t;m+=1;last=exit_t
 return en[:m],ex[:m],rs[:m]

def summarize(e,x,r):
 ey=pd.to_datetime(e,unit='m',utc=True).year.to_numpy();xy=pd.to_datetime(x,unit='m',utc=True).year.to_numpy();res={}
 for name,mask,minn,pfmin in [('train',(ey>=2019)&(xy<=2021),108,1.15),('validation',(ey>=2022)&(xy<=2023),72,1.1),('later',(ey>=2024)&(xy<=2026),72,1.1)]:
  z=r[mask];n=len(z);gain=float(z[z>0].sum());loss=float(-z[z<0].sum());pf=gain/loss if loss>0 else None;mean=float(z.mean()) if n else None
  res[name]={'n':n,'mean_R':mean,'pf':pf,'sum_R':float(z.sum()),'pass':bool(n>=minn and mean is not None and mean>0 and pf is not None and pf>=pfmin)}
 return res

def main():
 rows=[];total=0;inputs={};prefix_checks=[]
 for sym_i,sym in enumerate(REFS):
  f=load(sym);ts=f.index.asi8//M;op=f.open.to_numpy();hi=f.high.to_numpy();lo=f.low.to_numpy();sp=f.spread.to_numpy() if sym_i==0 else np.full(len(f),.00012) if sym_i==1 else op*.001;assert np.isfinite(sp).all() and (sp>=0).all();inputs[sym]={'sha256':REFS[sym][1],'rows':len(f)}
  for tf,look in itertools.product((60,240),(12,24)):
   i,s,a=signals(f,sym,tf,look)
   cut=pd.Timestamp('2022-01-01T00:00Z');prefix=f[f.index<cut];ip,sprefix,ap=signals(prefix,sym,tf,look);mask=f.index[i]<cut;assert np.array_equal(i[mask],ip) and np.array_equal(s[mask],sprefix) and np.array_equal(a[mask],ap),(sym,tf,look,'prefix divergence');prefix_checks.append({'symbol':sym,'tf':tf,'lookback':look,'signals':len(ip),'exact':True});del prefix
   for st,tgt,h in itertools.product((1.5,2.5),(2,3),(24,72)):
    row={'symbol':sym,'tf':tf,'lookback':look,'stop_atr':st,'target_R':tgt,'holding_hours':h,'raw_signals':len(i),'costs':{}}
    for c in (1,2):
     e,x,r=simulate(ts,op,hi,lo,sp,i,s,a,sym_i,c,st,tgt,h);total+=len(r);assert np.isfinite(r).all();row['costs'][str(c)]=summarize(e,x,r)
    row['train_pass']=all(row['costs'][str(c)]['train']['pass'] for c in (1,2));row['validation_pass']=row['train_pass'] and all(row['costs'][str(c)]['validation']['pass'] for c in (1,2));row['all_pass']=row['validation_pass'] and all(row['costs'][str(c)]['later']['pass'] for c in (1,2));rows.append(row)
  print(sym,'complete',len(rows),'configs',total,'trade-cost evaluations',flush=True);del f,ts,op,hi,lo,sp;gc.collect()
 assert len(rows)==96
 eligible=sorted((r for r in rows if r['all_pass']),key=lambda r:min(r['costs'][str(c)]['train']['mean_R'] for c in (1,2)),reverse=True)
 result={'classification':'Actual M1 single-position shadow screen, no native portfolio/wallet/MC or promotion; reused historical windows not independent OOS. Costs approximate; no swap/capacity/latency. Non-overlap per config, stop first, partition by both entry and exit year.','inputs':inputs,'prefix_checks':prefix_checks,'configs':len(rows),'trade_cost_evaluations':total,'train_pass':sum(r['train_pass'] for r in rows),'validation_pass':sum(r['validation_pass'] for r in rows),'all_pass':len(eligible),'eligible_ranked_by_train_only':eligible,'rows':rows};(P/'cp33f_trend_screen_actual.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2),flush=True)
if __name__=='__main__':main()
