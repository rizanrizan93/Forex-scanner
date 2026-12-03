#!/usr/bin/env python3
"""Actual V4-style bounded Native C# receipts. MC resamples sampled log equity changes, not prices."""
import argparse,gzip,hashlib,json,math
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def audit(arm,cost):
 d=P/'growth_train_2020/v4r03'/f'{arm}_B{cost}'; p=d/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
 assert (d/'exit_code').read_text().strip()=='0' and not (d/'receipt.json.v5_gate.json').exists()
 with gzip.open(p,'rt') as f:j=json.load(f)
 s=j['Summary'];c=s['cfg'];assert c['Cost']==cost and c['Leverage']==200 and c['LastYear']==2020 and s['ActualCutoff']=='2020-12-31T21:59:00Z'
 assert s['TotalContributions']==1000000 and not j['CashFlows'] and not j['Errors'] and not j['Open'] and not s['Quarantined'] and not s['ErrorCount'] and not s['OpenPositions'] and not s['AccountingBlock'] and s['ClockMonotonic']
 assert not j['SeedAudit']['Enabled'];a=j['ResearchAdmissionAudit'];assert not a['DDGuard'] and a['SlotLimit']==2147483647 and a['EntryMarginFraction']==1
 if arm=='CONTROL':
  ref=P/'growth_train_2020/v4_reopen'/f'CONTROL_B{cost}'
  pinned={1:'1a176a9284d77920f7a08c93a8eaa5fa58be7b260d629941642e3d1ef5c2e511',2:'6cfe95380e285b0a567079ae40628c6acb849f15d747c9ae834e724dd7cdbf66'}[cost]
  assert sha(p)==sha(ref/p.name)==pinned and p.read_bytes()==(ref/p.name).read_bytes() and 'V4RDownside' not in a
  result=json.loads((ref/'audit.json').read_text());assert result['sha256']==pinned
  result.update(classification='Exact paired V4R03 CONTROL native receipt; reuse existing identical equity MC, not new paths',control_raw_parity=True,new_mc_paths=0)
  with (d/'audit.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
  return result
 assert a['V4RDownside']==arm and a['DownsideChecks']>0 and 0<=a['DownsideWarmup']<=a['DownsideChecks'] and 0<=a['DownsideReduced']<=a['DownsideChecks'] and 0<=a['DownsideMinFactor']<=1 and not a['Halted']
 residual=1000000+math.fsum(x['NetProfit'] for x in j['OrderLedger'])-s['EndingBalance'];assert abs(residual)<max(.01,abs(s['EndingBalance'])*1e-10)
 v=np.array([x['Equity'] for x in j['EquityCurve']],float)
 if v[0]!=1000000:v=np.r_[1000000,v]
 if v[-1]!=s['EndingEquity']:v=np.r_[v,s['EndingEquity']]
 assert len(v)>97 and np.all(np.isfinite(v)) and np.all(v>0)
 r=np.diff(np.log(v));n=len(r);out={}
 for block in (12,24,48,96):
  rng=np.random.default_rng(20261202+block);m=math.ceil(n/block);vals=[]
  for _ in range(40):
   ix=(rng.integers(0,n-block+1,size=(100,m))[:,:,None]+np.arange(block)).reshape(100,-1)[:,:n]
   x=np.cumsum(r[ix],axis=1);x=np.c_[np.zeros(len(x)),x]
   vals.extend((1-np.exp(x-np.maximum.accumulate(x,axis=1))).max(axis=1))
  aa=np.array(vals);out[str(block)]={'paths':4000,'p95':float(np.quantile(aa,.95)*100),'breach60':int((aa>=.6).sum())}
 worst=max(z['p95'] for z in out.values());freq=s['AcceptedBaskets']/12
 gates={'profit':s['EndingBalance']>1000000,'dd':s['MaxEquityDDPct']<60,'mc':worst<60,'margin':s['MaxObservedMarginPct']<=50,'frequency':freq>=15}
 result={'classification':'Actual bounded native V4R03 active matured downside isolated wallet; not full $100 or independent OOS, sampled equity MC only','arm':arm,'cost':cost,'sha256':sha(p),'initial':1000000,'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'baskets':s['AcceptedBaskets'],'frequency':freq,'orders':s['Orders'],'fills':len(j['OrderLedger']),'peak_positions':j['Diagnostics']['MaximumSimultaneousPositions'],'ledger_residual':residual,'admission':a,'marks':len(v),'mc':out,'mc_worst':worst,'gates':gates,'all_numeric_gates':all(gates.values()),'new_mc_paths':16000}
 with (d/'audit.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('arm',choices=('CONTROL','DOWNSIDE04','DOWNSIDE06'));p.add_argument('cost',type=int,choices=(1,2));a=p.parse_args();print(json.dumps(audit(a.arm,a.cost),indent=2))
