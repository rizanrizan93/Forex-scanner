import json,gzip,glob,hashlib,math
from pathlib import Path
from collections import Counter
import numpy as np,pandas as pd
P=Path(__file__).parent

def features(b,tf):
 b=b[b['count']>=int(tf*.75)].copy().reset_index(drop=True)
 h,l,c,o=(b[x] for x in ['high','low','close','open']);p=c.shift(1)
 tr=pd.concat([h-l,(h-p).abs(),(l-p).abs()],axis=1).max(axis=1);atr=tr.rolling(14,min_periods=14).mean().shift(1)
 # 2-right confirmed swing, only exposed on confirmation bar
 ph=h.shift(2);pl=l.shift(2)
 is_h=(ph>h.shift(4))&(ph>h.shift(3))&(ph>h.shift(1))&(ph>h)
 is_l=(pl<l.shift(4))&(pl<l.shift(3))&(pl<l.shift(1))&(pl<l)
 last_hi=ph.where(is_h).ffill();last_lo=pl.where(is_l).ffill()
 prev_hi=last_hi.shift(1).where(is_h).ffill();prev_lo=last_lo.shift(1).where(is_l).ffill()
 b['structure']=(last_hi<prev_hi)&(last_lo<prev_lo)
 b['bias']=(c.ewm(span=20,adjust=False).mean()<c.ewm(span=50,adjust=False).mean())&(c<c.ewm(span=20,adjust=False).mean())&b.structure
 prevhigh=h.rolling(10,min_periods=10).max().shift(1);prevlow=l.rolling(10,min_periods=10).min().shift(1)
 b['sweep']=(h>prevhigh)&(c<prevhigh)&(c<o)&((h-c)>=.5*atr)
 b['displacement']=(c<o)&((o-c)>=atr)&(c<prevlow)
 b['trigger']=(b.sweep|b.displacement).rolling(3,min_periods=3).max().fillna(0).astype(bool)
 return b[['available_min','structure','bias','sweep','displacement','trigger']]

F={};checks=0;bar_counts={}
for s in ('XAU','EUR','BTC'):
 for tf in (60,240):
  f=P/f'{s}_H{tf//60}.csv';b=pd.read_csv(f);g=features(b,tf);F[s,tf]=g;bar_counts[f'{s}_H{tf//60}']=len(g)
  for n in [len(b)//3,2*len(b)//3]:
   a=features(b.iloc[:n],tf);cut=int(b.iloc[n-1].available_min);assert a.equals(g[g.available_min<=cut].reset_index(drop=True));checks+=1
   q=b.copy();q.loc[n:,['open','high','low','close']]*=2;assert features(q,tf).loc[lambda x:x.available_min<=cut].reset_index(drop=True).equals(a);checks+=1

def lookup(s,tf,t):
 g=F[s,tf];i=np.searchsorted(g.available_min.to_numpy(),t-2,side='right')-1
 if i<0 or t-int(g.iloc[i].available_min)>tf*3:return None
 return g.iloc[i]

def ledger(cost):
 f=next(P.glob(f'runs/r3_grid_b{cost}/*M065*.json.gz'));j=json.load(gzip.open(f,'rt'));return {(x['Entry'],x['Symbol'],x['Origin']):x for x in j['Ledger']}
L={c:ledger(c) for c in (1,2)};assert set(L[1])==set(L[2]);rows=[]
for k in sorted(L[1]):
 t=int(pd.Timestamp(k[0]).timestamp())//60;s=k[1][:3];h1=lookup(s,60,t);h4=lookup(s,240,t);rows.append({'entry':k[0],'symbol':k[1],'origin':k[2],'h4_bias':bool(h4 is not None and h4.bias),'h1_trigger':bool(h1 is not None and h1.trigger),'missing':h1 is None or h4 is None,**{f'r{c}':L[c][k]['Pnl']/(L[c][k]['BalanceAfter']-L[c][k]['Pnl']) for c in (1,2)}})

def metric(v):
 return {'n':len(v),'mean_return_pct':100*float(np.mean(v)) if v else None,'win_pct':100*float(np.mean(np.array(v)>0)) if v else None,'sum_log_returns':sum(math.log1p(x) for x in v)}
filters={'all':lambda x:True,'h4_structure_bias':lambda x:x['h4_bias'],'h1_sweep_or_displacement':lambda x:x['h1_trigger'],'both':lambda x:x['h4_bias'] and x['h1_trigger']}
out={'classification':'ex-post conditional normalized returns from actual R3-D065 baskets; indicators causal on completed bars, no filtered native rerun, no portfolio/floating DD estimate, not independent OOS','price_data':'canonical M1 UTC; >=75% minutes per bar; 2-minute availability buffer; max age 3 bars','feature_definitions':'H4 EMA20<50 + close<EMA20 + two confirmed lower highs and lows. H1 sweep of prior 10 highs with bearish rejection >=0.5 prior ATR14 OR bearish displacement >=prior ATR14 breaking prior 10 low, in last 3 completed H1 bars. Pivots 2-left/2-right, confirmed at right bar close.','prefix_future_checks':checks,'complete_bar_counts':bar_counts,'basket_count':len(rows),'missing_features':sum(x['missing'] for x in rows),'results':{},'rows':rows}
for name,fn in filters.items():
 out['results'][name]={}
 for period,subset in [('all',rows),('2019-2022',[x for x in rows if x['entry'][:4]<'2023']),('2023-2026',[x for x in rows if x['entry'][:4]>='2023'])]:
  out['results'][name][period]={str(c):metric([x[f'r{c}'] for x in subset if fn(x)]) for c in (1,2)}
(P/'P1_H4_H1_CONDITIONAL_AUDIT.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='rows'},indent=2))
