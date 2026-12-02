import gzip,json,sys,hashlib,glob,math
from pathlib import Path
import numpy as np
P=Path(__file__).parent
BLOCKS=(12,24,48,96);PATHS=4000;SEED=20261202

def audit(path):
 with gzip.open(path,'rt') as f:j=json.load(f)
 s=j['Summary'];v=np.array([x['Equity'] for x in j['EquityCurve']],dtype=float)
 assert len(v)>2 and np.all(np.isfinite(v)) and np.all(v>0) and not j['CashFlows'] and not j['Errors'] and not j['Open']
 if v[-1]!=s['EndingEquity']:v=np.r_[v,s['EndingEquity']]
 r=np.diff(np.log(v));n=len(r);out={}
 for b in BLOCKS:
  rng=np.random.default_rng(SEED+b);results=[];m=math.ceil(n/b)
  for k in range(0,PATHS,200):
   size=min(PATHS-k,200);starts=rng.integers(0,n-b+1,size=(size,m));idx=(starts[:,:,None]+np.arange(b)).reshape(size,-1)[:,:n];z=np.cumsum(r[idx],axis=1);z=np.c_[np.zeros(size),z];dd=1-np.exp(z-np.maximum.accumulate(z,axis=1));results.extend(dd.max(axis=1))
  a=np.array(results);out[str(b)]={'p95_dd_pct':float(np.quantile(a,.95)*100),'breach_60':int((a>=.6).sum())}
 p=Path(path);return {'case':s['cfg']['Name'],'cost':s['cfg']['Cost'],'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'pf':s['PF'],'baskets':s['Baskets'],'xau_baskets':s['XauBaskets'],'eur_baskets':s['EurBaskets'],'btc_baskets':s['BtcBaskets'],'equity_marks':len(v),'mc':out,'worst_p95':max(x['p95_dd_pct'] for x in out.values()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'annual':j['Annual']}

if __name__=='__main__':
 paths=[]
 for a in sys.argv[1:]:paths.extend(glob.glob(a))
 out=[]
 for f in paths:
  a=audit(f);out.append(a);print(json.dumps({k:v for k,v in a.items() if k!='annual'}),flush=True)
 (P/'MC_NEW_RECEIPT.json').write_text(json.dumps({'method':'Moving noncircular contiguous block bootstrap on native sampled log equity returns, no execution resimulation; initial peak included, terminal equity appended if needed','paths_per_block':PATHS,'seed':SEED,'blocks':BLOCKS,'results':out},indent=2)+'\n')
