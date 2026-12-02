"""Diagnostic only: calendar-day equity resampling within each historical lifecycle.
No price path, orders, fees, or intraday floating DD re-executed.
"""
import datetime as dt,gzip,hashlib,json,math,sys
from pathlib import Path
import numpy as np

def extract(p,key):
 marker=('"'+key+'":').encode();buf=b''
 with gzip.open(p,'rb') as f:
  while True:
   block=f.read(1<<20)
   if not block:raise ValueError(key)
   buf+=block; i=buf.find(marker)
   if i>=0:buf=buf[i+len(marker):];break
   buf=buf[-len(marker):]
  # JSON value is an array of scalar-only dictionaries; use raw decoder safely.
  while True:
   try:return json.JSONDecoder().raw_decode(buf.decode())[0]
   except (json.JSONDecodeError,UnicodeDecodeError):
    b=f.read(1<<20)
    if not b:raise
    buf+=b
    if len(buf)>50_000_000:raise ValueError('oversize value')

def calendar_eq(rows):
 daily={}
 for x in rows:
  k=dt.date.fromisoformat(x['At'][:10]);daily[k]=float(x['Equity'])
 keys=sorted(daily);dates=[];v=[];last=100.;d=keys[0]
 while d<=keys[-1]:
  last=daily.get(d,last);dates.append(d);v.append(last);d+=dt.timedelta(days=1)
 return dates,np.array(v)

def run_mc(parts,block,seed,paths=4000):
 rng=np.random.default_rng(seed);results=[];ending=[]
 for k in range(0,paths,100):
  size=min(paths-k,100);pieces=[]
  for r in parts:
   n=len(r);m=math.ceil(n/block);idx=(rng.integers(0,n-block+1,size=(size,m))[:,:,None]+np.arange(block)).reshape(size,-1)[:,:n];pieces.append(r[idx])
  z=np.cumsum(np.concatenate(pieces,axis=1),axis=1);z=np.c_[np.zeros(size),z];dd=1-np.exp(z-np.maximum.accumulate(z,axis=1));results.extend(dd.max(axis=1));ending.extend(z[:,-1]);
 a=np.array(results);return {'p50_dd_pct':float(np.quantile(a,.5)*100),'p95_dd_pct':float(np.quantile(a,.95)*100),'p99_dd_pct':float(np.quantile(a,.99)*100),'breach_60_pct':float(np.mean(a>=.6)*100),'paths':paths}

def audit(p):
 rows=extract(p,'EquityCurve');d,v=calendar_eq(rows);r=np.diff(np.log(v));assert np.all(np.isfinite(r));idx=next(i for i,x in enumerate(d) if x>=dt.date(2019,6,20));parts=[r[:idx],r[idx:]];res={}
 for b in (10,20,40,80):
  res[str(b)]={name:run_mc(ps,b,20261202+b+i) for i,(name,ps) in enumerate((('seed_only',[parts[0]]),('growth_only',[parts[1]]),('phase_preserving_full',parts)))}
 return {'classification':'calendar-day equity bootstrap, separated by archived historical handoff; not original mark MC and not market-path execution or future prediction','source':str(p),'source_sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest(),'calendar_days':len(v),'seed_return_days':len(parts[0]),'growth_return_days':len(parts[1]),'handoff':'2019-06-20 (archived event; not a future trigger)','results':res,'total_paths':48000}
if __name__=='__main__':
 p=sys.argv[1];out=sys.argv[2];a=audit(p);Path(out).write_text(json.dumps(a,indent=2)+'\n');print(json.dumps(a,indent=2))
