from pathlib import Path
import zipfile,numpy as np,pandas as pd
from numba import njit
ROOT=Path('/mnt/data');ARCH=ROOT/'rizan_inputs/RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip'
@njit
def outcomes(idx,side,atr,sl,tp,hold,t,o,h,l,c,cost):
 n=len(idx); ends=np.empty(n,np.int64); pnl=np.empty(n); low=np.empty(n); high=np.empty(n); stop=np.empty(n)
 for k in range(n):
  i=idx[k];d=side[k];p=o[i];s=atr[k]*sl;q=atr[k]*tp;ct=cost[i];stop[k]=s+ct;mn=0.;mx=0.;ex=p;j=i
  while j<len(t) and t[j]<t[i]+hold:
   a=d*(o[j]-p);adverse=(l[j]-p if d==1 else p-h[j]);favorable=(h[j]-p if d==1 else p-l[j])
   if a<=-s:ex=o[j];mn=min(mn,a);break
   if a>=q:ex=p+d*q;mx=max(mx,q);break
   if adverse<=-s:ex=p-d*s;mn=min(mn,-s);break
   if favorable>=q:ex=p+d*q;mn=min(mn,adverse);mx=max(mx,q);break
   mn=min(mn,adverse);mx=max(mx,favorable);ex=c[j]
   if j+1==len(t) or t[j+1]>=t[i]+hold:break
   j+=1
  ends[k]=t[j];pnl[k]=d*(ex-p)-ct;low[k]=min(mn,d*(ex-p))-ct;high[k]=max(mx,d*(ex-p))-ct
 return ends,pnl,low,high,stop
def read(sym):
 name='eur' if sym==0 else 'xau';z=zipfile.ZipFile(ARCH)
 with z.open('inputs/'+name+'_2012_2026.csv') as f:d=pd.read_csv(f,usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []))
 d.index=pd.to_datetime(d.pop('timestamp'),utc=True).dt.tz_localize(None).dt.tz_localize('Europe/London',ambiguous='raise',nonexistent='raise').dt.tz_convert('UTC');assert d.index.is_unique and d.index.is_monotonic_increasing
 # Reindex archived spread under the corrected clock, same method as restoration script.
 if sym:
  # original clock labels are recovered from corrected index by London conversion
  original=d.index.tz_convert('Europe/London').tz_localize(None).tz_localize('UTC').asi8
  ix=np.searchsorted(original,d.index.asi8,side='right')-1;values=d.spread.to_numpy()[np.maximum(ix,0)].copy();values[ix<0]=.26;d['spread']=values
 return d
