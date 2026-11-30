"""Public Dukascopy H1 BID candles, separate from private native data.
No upload of private prices. All monthly responses must decode and pass coverage checks.
"""
import calendar,concurrent.futures,datetime as dt,hashlib,json,lzma,struct,time,urllib.request
from pathlib import Path
import numpy as np
UTC=dt.timezone.utc
START=dt.datetime(2011,1,1,tzinfo=UTC);END=dt.datetime(2026,11,13,3,tzinfo=UTC)
ROOT=Path('public_h1');ROOT.mkdir(exist_ok=True)
def task(x):
 sym,y,m=x;div=100000 if sym=='EURUSD' else 1000
 base=dt.datetime(y,m,1,tzinfo=UTC);last=calendar.monthrange(y,m)[1]*86400
 url=f'https://datafeed.dukascopy.com/datafeed/{sym}/{y}/{m-1:02d}/BID_candles_hour_1.bi5'
 dest=ROOT/f'{sym}_{y}_{m:02}.bi5'
 for k in range(3):
  try:
   if dest.exists():raw=dest.read_bytes()
   else:
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'*/*'})
    with urllib.request.urlopen(req,timeout=20) as f:raw=f.read()
   dec=lzma.decompress(raw);assert len(dec)%24==0
   rows=[]
   for s,o,c,l,h,v in struct.iter_unpack('>5If',dec):
    assert s<last and s%3600==0 and 0<l<=min(o,c)<=max(o,c)<=h
    if v>0:rows.append((int(base.timestamp())+s,o/div,h/div,l/div,c/div,v))
   assert len(rows)>=100
   assert all(rows[i][0]<rows[i+1][0] for i in range(len(rows)-1))
   dest.write_bytes(raw)
   return x,rows,hashlib.sha256(raw).hexdigest()
  except Exception as e:
   if dest.exists():dest.unlink()
   if k==2:raise RuntimeError(f'{x} {type(e).__name__} {e}') from e
   time.sleep(1+k)
def main():
 tasks=[(s,y,m) for s in ('EURUSD','XAUUSD') for y in range(2011,2027) for m in range(1,13) if dt.datetime(y,m,1,tzinfo=UTC)<END]
 result=[];errors=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
  fs={pool.submit(task,t):t for t in tasks}
  for i,f in enumerate(concurrent.futures.as_completed(fs),1):
   try:result.append(f.result())
   except Exception as e:errors.append(str(e));print('DATA_FAIL',e,flush=True)
   if i%40==0:print('DOWNLOAD_PROGRESS',i,len(tasks),'errors',len(errors),flush=True)
   if len(errors)>=8:
    for q in fs:q.cancel()
    raise RuntimeError('Public source unavailable; abort without substituting synthetic data')
 if errors:raise RuntimeError(f'Missing months: {errors}')
 manifest={'Source':'Dukascopy public H1 BID, volume>0','Cutoff':END.isoformat(),'Months':[],'Assets':{}}
 for sym in ('EURUSD','XAUUSD'):
  z=sorted([x for x in result if x[0][0]==sym],key=lambda x:x[0]);a=np.array([r for _,rows,_ in z for r in rows],dtype=np.float64)
  a=a[(a[:,0]>=START.timestamp())&(a[:,0]<END.timestamp())]
  assert np.all(np.diff(a[:,0])>0) and a.shape[0]>75000
  # no partially completed last hour and validate asset units, yearly density.
  assert a[-1,0]>=END.timestamp()-7*86400
  assert (a[:,1].min()>.5 and a[:,3].max()<3) if sym=='EURUSD' else (a[:,1].min()>300 and a[:,2].max()<20000)
  years={}
  for y in range(2011,2027):
   n=int(((a[:,0]>=dt.datetime(y,1,1,tzinfo=UTC).timestamp())&(a[:,0]<dt.datetime(y+1,1,1,tzinfo=UTC).timestamp())).sum());assert n>3500,(sym,y,n);years[y]=n
  out=ROOT/f'{sym}.npy';np.save(out,a)
  manifest['Assets'][sym]={'Rows':len(a),'SHA256':hashlib.sha256(out.read_bytes()).hexdigest(),'AnnualRows':years,'First':dt.datetime.fromtimestamp(a[0,0],UTC).isoformat(),'Last':dt.datetime.fromtimestamp(a[-1,0],UTC).isoformat()}
  manifest['Months'].extend([{'Key':list(k),'Rows':len(r),'SHA256':h} for k,r,h in z])
 Path('H1_DATA_MANIFEST.json').write_text(json.dumps(manifest,indent=2))
 print('DATA_VERIFIED',json.dumps(manifest['Assets']),flush=True)
if __name__=='__main__':main()
