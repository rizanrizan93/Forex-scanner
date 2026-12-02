import numpy as np, pathlib, gzip, json, math, hashlib
P=pathlib.Path(__file__).parent
out={}
for arm in ('control_b1','control_b2','v5_active_b1','v5_active_b2'):
 p=next((P/'runs'/arm).glob('*.json.gz'));j=json.load(gzip.open(p,'rt'));v=np.array([x['Equity'] for x in j['EquityCurve']],dtype=float)
 assert len(v)>97 and np.all(np.isfinite(v)) and np.all(v>0) and not j['CashFlows'] and not j['Open'] and not j['Errors']
 if v[0]!=100:v=np.r_[100,v]
 if v[-1]!=j['Summary']['EndingEquity']:v=np.r_[v,j['Summary']['EndingEquity']]
 r=np.diff(np.log(v));n=len(r);res={}
 for block in (12,24,48,96):
  rng=np.random.default_rng(20261202+block);m=math.ceil(n/block);vals=[]
  for k in range(0,4000,200):
   ix=(rng.integers(0,n-block+1,size=(200,m))[:,:,None]+np.arange(block)).reshape(200,-1)[:,:n];x=np.cumsum(r[ix],axis=1);x=np.c_[np.zeros(len(x)),x];dd=1-np.exp(x-np.maximum.accumulate(x,axis=1));vals.extend(dd.max(axis=1))
  a=np.array(vals);res[str(block)]={'P95DDPct':float(np.quantile(a,.95)*100),'P50DDPct':float(np.quantile(a,.5)*100),'breach60':int((a>=.6).sum()),'paths':4000}
 out[arm]={'marks':len(v),'baskets':j['Summary']['Baskets'],'raw_sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest(),'blocks':res,'worst_p95':max(x['P95DDPct'] for x in res.values())}
result={'classification':'Diagnostic moving noncircular block bootstrap on sampled equity returns, NOT market path resimulation. Six months, active samples only 12-14 baskets. No promotion or inference of future risk. Off receipt is byte-identical to control, so not counted twice.','seed':20261202,'total_paths':64000,'results':out}
(P/'PILOT_MC.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:{'baskets':v['baskets'],'marks':v['marks'],'worst_p95':v['worst_p95']} for k,v in out.items()},indent=2))
