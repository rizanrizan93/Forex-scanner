#!/usr/bin/env python3
"""Phase-A raw family challenger, 2-year prior settled walk-forward. No native wallet."""
from pathlib import Path
import collections,sys,json,math,hashlib
import numpy as np,pandas as pd
from numba import njit
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'legacy/freeze10512'))
from signal_generators import generate,gen
s=(P/'cp12a_seed.py').read_text();block=s[s.index('@njit(cache=True)\ndef shadow('):s.index('\ndef select(')].replace('@njit(cache=True)','@njit(cache=False)');exec(compile(block,'cp12a_seed.py','exec'))
minute=lambda y:int(pd.Timestamp(f'{y}-01-01',tz='UTC').value//60_000_000_000)
START=minute(2012);END=minute(2019);CUT=minute(2016)

def load(name):
 cols=['timestamp','open','high','low','close']+(['spread'] if name=='xau' else []);chunks=[]
 for x in pd.read_csv(P/f'november_research/data/corrected/{name}_2012_2026.csv',usecols=cols,chunksize=300000):
  x['timestamp']=pd.to_datetime(x.timestamp,utc=True);chunks.append(x[x.timestamp<pd.Timestamp('2019-01-01',tz='UTC')]);
  if x.timestamp.iloc[-1]>=pd.Timestamp('2019-01-01',tz='UTC'):break
 d=pd.concat(chunks,ignore_index=True).set_index('timestamp');assert d.index.is_unique and d.index.is_monotonic_increasing;return d

def raw(ds,sid,cut):
 d=ds[sid];other=ds[1-sid]; a=generate(d,sid,cut);b=gen(d,other,sid,cut)
 return {**{'OPEN|'+repr(k):v[:,:5] for k,v in a.items()},**{'CROSS|'+repr(k):v[:,:5] for k,v in b.items()}}

def outcomes(d,sid,rows):
 t=d.index.asi8//60_000_000_000;o,h,l=[d[k].to_numpy() for k in ('open','high','low')];sp=d.spread.to_numpy() if sid else np.full(len(d),.00001)
 cache={};out={}
 for key,v in rows.items():
  x=[]
  for a,_,side,atr,anchor in v:
   at=int(a);side=int(side);k=(at,side,float(atr),float(anchor));i=np.searchsorted(t,at);assert i<len(t) and t[i]==at
   if k not in cache:
    ca,r1=shadow(t,o,h,l,sp,i,side,atr,anchor,sid,1.25,5.,480,1);cb,r2=shadow(t,o,h,l,sp,i,side,atr,anchor,sid,1.25,5.,480,2);cache[k]=(int(max(ca,cb)),float(r1),float(r2))
   x.append((at,*cache[k]))
  out[key]=np.array(x,dtype=[('t','i8'),('avail','i8'),('r1','f8'),('r2','f8')]);
 return out,len(cache)

def eligible(a,year):
 x=a[(a['t']>=minute(year-2))&(a['t']<minute(year))&(a['avail']<minute(year))]
 for y in (year-2,year-1):
  q=x[(x['t']>=minute(y))&(x['t']<minute(y+1))]
  if len(q)<30:return None
  w=1+.02*np.column_stack([q['r1'],q['r2']]);
  if np.any(w<=0) or np.any(np.log(w).mean(axis=0)<=0):return None
 w=1+.02*np.column_stack([x['r1'],x['r2']]);v=np.log(w);score=float((v.mean(axis=0)-v.std(axis=0,ddof=1)/np.sqrt(len(v))).min())
 return (score,len(x)) if score>0 else None

def choose(out,years):
 result=[];selected=[]
 for year in years:
  scores=[(s[0],k,s[1]) for k,a in out.items() if (s:=eligible(a,year)) is not None];scores.sort(key=lambda z:(-z[0],z[1]));
  if not scores:result.append(dict(year=year,key=None,eligible=0));continue
  score,key,n=scores[0];a=out[key];v=a[(a['t']>=minute(year))&(a['t']<minute(year+1))];result.append(dict(year=year,key=key,eligible=len(scores),score=score,train_n=n,signals=len(v)));selected.extend((year,key,int(x['t']),int(x['avail']),float(x['r1']),float(x['r2'])) for x in v)
 return result,selected

def metrics(rows,lo,hi):
 a=[r for r in rows if lo<=r[0]<hi and r[3]<END];return dict(n=len(a),mean_r1=float(np.mean([r[4] for r in a])) if a else None,mean_r2=float(np.mean([r[5] for r in a])) if a else None,censored=sum(lo<=r[0]<hi and r[3]>=END for r in rows))

def main():
 ds=[load(n) for n in ('eur','xau')];pre=[d[d.index<pd.Timestamp('2016-01-01',tz='UTC')].copy() for d in ds];report={};rows=[]
 for sid,sym in enumerate(('EURUSD','XAUUSD')):
  full=raw(ds,sid,END);prefix=raw(pre,sid,CUT);assert full.keys()==prefix.keys();assert all(np.array_equal(full[k][full[k][:,0]<CUT],prefix[k]) for k in full),sym
  out,n=outcomes(ds[sid],sid,full);pout,pn=outcomes(pre[sid],sid,prefix)
  picks,selected=choose(out,range(2014,2019));pp,_=choose(pout,range(2014,2016));assert pp==picks[:2],(sym,pp,picks[:2]);a=metrics(selected,2014,2016);b=metrics(selected,2016,2019)
  passed=all(v['n']>=30 and v['mean_r1']>0 and v['mean_r2']>0 for v in (a,b));report[sym]={'formula_keys':len(full),'raw_rows':sum(len(v) for v in full.values()),'unique_shadow_geometries':n,'paired_cost_evals':2*n,'prefix_unique_shadow_geometries':pn,'prefix_raw_exact':True,'prefix_selection_exact':True,'decisions':picks,'2014_2015':a,'2016_2018':b,'screen_pass':bool(passed)};rows.extend([dict(symbol=sym,year=y,key=k,t=t,avail=av,r1=r1,r2=r2) for y,k,t,av,r1,r2 in selected]);print(sym,json.dumps(report[sym]),flush=True);del full,prefix,out,pout
 (P/'CP16B_WALKFORWARD.json').write_text(json.dumps(report,indent=2)+'\n');(P/'CP16B_SELECTED.json').write_text(json.dumps(rows,separators=(',',':'))+'\n')
if __name__=='__main__':main()
