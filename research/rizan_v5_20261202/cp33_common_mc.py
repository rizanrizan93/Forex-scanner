#!/usr/bin/env python3
"""CP17-equivalent sampled-equity bootstrap on an actual terminal receipt.
Not price-path reexecution. Four block lengths, 4,000 paths each.
"""
import argparse,gzip,hashlib,json,math
from pathlib import Path
import numpy as np

def audit(path):
    with gzip.open(path,'rt') as f:j=json.load(f)
    s=j['Summary'];assert s['ActualCutoff']=='2026-11-13T03:00:00Z' and s['TotalContributions']==100 and not j['Errors'] and not j['Open'] and not j['CashFlows']
    v=np.array([x['Equity'] for x in j['EquityCurve']],float)
    if v[0]!=100:v=np.r_[100,v]
    if v[-1]!=s['EndingEquity']:v=np.r_[v,s['EndingEquity']]
    del j
    assert len(v)>97 and np.all(np.isfinite(v)) and np.all(v>0)
    r=np.diff(np.log(v));n=len(r);result={}
    for block in (12,24,48,96):
        rng=np.random.default_rng(20261202+block);m=math.ceil(n/block);vals=[]
        for k in range(0,4000,100):
            ix=(rng.integers(0,n-block+1,size=(100,m))[:,:,None]+np.arange(block)).reshape(100,-1)[:,:n]
            x=np.cumsum(r[ix],axis=1);x=np.c_[np.zeros(len(x)),x]
            dd=1-np.exp(x-np.maximum.accumulate(x,axis=1));vals.extend(dd.max(axis=1))
        a=np.array(vals);result[str(block)]={'paths':4000,'seed':20261202+block,'P95DDPct':float(np.quantile(a,.95)*100),'P50DDPct':float(np.quantile(a,.5)*100),'breach60':int((a>=.6).sum())}
        print(block,result[str(block)],flush=True)
    return {'classification':'CP17-method sampled equity bootstrap, not market-path replay; same terminal equity series as V4-method MC, not independent series','raw_sha256':hashlib.file_digest(path.open('rb'),'sha256').hexdigest(),'marks':len(v),'paths':16000,'blocks':result,'worst_p95':max(x['P95DDPct'] for x in result.values())}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('receipt',type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();r=audit(a.receipt)
    with a.out.open('x') as f:json.dump(r,f,indent=2);f.write('\n')
