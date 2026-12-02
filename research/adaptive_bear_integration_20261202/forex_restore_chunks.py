from pathlib import Path
import numpy as np,pandas as pd,sys
P=Path(__file__).parent;R=P/'native_inputs';sym=sys.argv[1];assert sym in ('EUR','XAU');limit=int(sys.argv[2]) if len(sys.argv)>2 else 3
D=P/(sym.lower()+'_parts');D.mkdir(exist_ok=True);n=0;tail=None;last=None;lastroll=None
for i,c in enumerate(pd.read_csv(R/'raw'/f'{sym.lower()}_2012_2026.csv',chunksize=400000)):
 original=pd.to_datetime(c.timestamp,utc=True)
 corrected=original.dt.tz_localize(None).dt.tz_localize('Europe/London',ambiguous='raise',nonexistent='raise').dt.tz_convert('UTC')
 last=corrected.iloc[-1];assert corrected.is_unique and corrected.is_monotonic_increasing
 path=D/f'{i:02}.csv'
 if sym=='XAU':
  raw=c[['spread','roll','buy_ok','sell_ok']].copy();raw['ts']=original.astype('int64').to_numpy();pool=raw if tail is None else pd.concat([tail,raw],ignore_index=True);tail=raw.tail(120).copy()
  if not path.exists() or i==13:
   ix=np.searchsorted(pool.ts.to_numpy(),corrected.astype('int64'),side='right')-1;valid=ix>=0;ix=np.maximum(ix,0)
   for col in ('spread','roll','buy_ok','sell_ok'):
    values=pool[col].to_numpy()[ix].copy();values[~valid]=.26 if col=='spread' else 0;c[col]=values
   lastroll=int(c['roll'].iloc[-1])
 if path.exists():continue
 c.timestamp=corrected.dt.strftime('%Y-%m-%d %H:%M:%S')+'+00:00'
 p=path.with_suffix('.tmp');c.to_csv(p,index=False,header=i==0);p.rename(path);print(sym,i,len(c),path.stat().st_size,flush=True);n+=1
 if n>=limit:break
else:
 ext=pd.read_csv(P/'ext'/f'{sym}.csv');ext.timestamp=pd.to_datetime(ext.timestamp,utc=True);ext=ext[ext.timestamp>last].copy()
 if sym=='XAU':
  if lastroll is None:
   with (D/f'{i:02}.csv').open('rb') as f:
    f.seek(-1000,2);lastroll=int(f.read().splitlines()[-1].split(b',')[6])
  days=pd.date_range(last.normalize()-pd.Timedelta(days=2),ext.timestamp.iloc[-1].normalize()+pd.Timedelta(days=2),freq='D').tz_convert('America/New_York').normalize().unique();rolltimes=[];weights=[]
  for day in days:
   at=day+pd.Timedelta(hours=17)
   if day.dayofweek<5 and at>last:rolltimes.append(at.value);weights.append(3 if day.dayofweek==2 else 1)
  counts=np.cumsum(weights);idx=np.searchsorted(rolltimes,ext.timestamp.astype('int64'),side='right');ext['roll']=lastroll+np.where(idx>0,counts[np.maximum(idx-1,0)],0);ext['spread']=.26;ext['buy_ok']=0;ext['sell_ok']=0;ext=ext[['timestamp','open','high','low','close','spread','roll','buy_ok','sell_ok']]
 ext.timestamp=ext.timestamp.dt.strftime('%Y-%m-%d %H:%M:%S')+'+00:00';ext.to_csv(D/'99.csv',index=False,header=False);print(sym,'ext',len(ext),flush=True)
