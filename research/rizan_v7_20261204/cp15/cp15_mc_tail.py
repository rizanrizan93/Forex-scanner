import pathlib,sys,json,gzip,hashlib
import numpy as np
P=pathlib.Path(__file__).resolve().parent
out={}
for cost in (1,2):
 d=P/f'cp13runs/R/B{cost}'; p=next(d.glob(f'*_B_cost{cost}.json.gz'))
 a=json.loads((d/'audit.json').read_text()); assert hashlib.sha256(p.read_bytes()).hexdigest()==a['receipt_sha256']
 with gzip.open(p,'rt') as f:j=json.load(f)
 v=np.array([x['Equity'] for x in j['EquityCurve']],float)
 if v[0]!=100:v=np.r_[100,v]
 if v[-1]!=j['Summary']['EndingEquity']:v=np.r_[v,j['Summary']['EndingEquity']]
 r=np.diff(np.log(v));n=len(r);blocks={}
 for block in (12,24,48,96):
  rng=np.random.default_rng(20261205+block+cost*1000);m=(n+block-1)//block;vals=[]
  for _ in range(40):
   ix=(rng.integers(0,n-block+1,size=(100,m))[:,:,None]+np.arange(block)).reshape(100,-1)[:,:n]
   x=np.cumsum(r[ix],axis=1);x=np.c_[np.zeros(len(x)),x];vals.extend((1-np.exp(x-np.maximum.accumulate(x,axis=1))).max(axis=1))
  z=np.array(vals); old=a['mc'][str(block)];assert int((z>=.6).sum())==old['breach60'];assert abs(np.quantile(z,.95)*100-old['p95'])<1e-9
  blocks[str(block)]={'paths':4000,'p50':float(np.quantile(z,.5)*100),'p95':float(np.quantile(z,.95)*100),'p99':float(np.quantile(z,.99)*100),'max':float(z.max()*100),'breach60':int((z>=.6).sum()),'breach70':int((z>=.7).sum()),'breach80':int((z>=.8).sum())}
 out[str(cost)]={'same_seeds_reproduction_not_new_paths':True,'blocks':blocks,'total_paths':16000,'breach60':sum(x['breach60'] for x in blocks.values()),'breach70':sum(x['breach70'] for x in blocks.values()),'breach80':sum(x['breach80'] for x in blocks.values())}
(P/'CP15_MC_TAIL_DIAGNOSTIC.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
