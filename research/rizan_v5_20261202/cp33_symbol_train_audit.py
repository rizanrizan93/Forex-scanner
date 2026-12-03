#!/usr/bin/env python3
"""Actual CP33B symbol stress-cap 2020 audit; sampled-equity MC, not price paths."""
import argparse,gzip,hashlib,json,math
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
PIN={1:'9c71799579a926bca56410cf59fb1c372f798a9c9300874d33cabe63fb7868e9',2:'41cae10d0eaf404a378c809ec3f8113e5e8bf5aa38e3f3b15a115c307ccf80a1'}
MC={1:33.225959953975234,2:35.22699849949471}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def audit(arm,cost):
 d=P/'growth_train_2020/symbol_runs'/f'{arm}_B{cost}';p=d/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
 assert (d/'exit_code').read_text().strip()=='0'
 with gzip.open(p,'rt') as f:j=json.load(f)
 s=j['Summary'];c=s['cfg'];g=json.loads((d/'receipt.json.v5_gate.json').read_text())
 assert c['Cost']==cost and c['Leverage']==200 and c['LastYear']==2020 and s['ActualCutoff']=='2020-12-31T21:59:00Z'
 assert s['TotalContributions']==1000000 and not j['CashFlows'] and not j['Errors'] and not j['Open'] and not s['Quarantined'] and not s['ErrorCount'] and not s['OpenPositions'] and not s['AccountingBlock'] and s['ClockMonotonic']
 assert not j['SeedAudit']['Enabled'] and g['cp33SymbolFactor']==arm and g['seedCap']==.06 and g['Unresolved']==0 and g['growthEnabled'] and g['seedSizing']
 cfg=g['growthConfig'];assert cfg['SymbolStressCap']=={'CONTROL':.04,'SYMBOL05':.05,'SYMBOL06':.06,'SYMBOL08':.08}[arm] and cfg['PortfolioStressCap']==.10 and cfg['MarginCap']==.5 and cfg['Stress']==1.5 and cfg['PositionLimit'] is None
 assert g['attempts']==s['Orders']==g['accepted']+sum(g['denied'].values()) and g['accepted']==len(j['OrderLedger'])
 residual=1000000+math.fsum(x['NetProfit'] for x in j['OrderLedger'])-s['EndingBalance'];assert abs(residual)<max(.01,abs(s['EndingBalance'])*1e-10)
 v=np.array([x['Equity'] for x in j['EquityCurve']],float)
 if v[0]!=1000000:v=np.r_[1000000,v]
 if v[-1]!=s['EndingEquity']:v=np.r_[v,s['EndingEquity']]
 assert len(v)>97 and np.all(np.isfinite(v)) and np.all(v>0)
 out={};new_paths=0
 if arm=='CONTROL':
  ref=P/'growth_train_2020/diagnostic'/f'TRACE_B{cost}'/p.name
  assert sha(p)==sha(ref)==PIN[cost] and p.read_bytes()==ref.read_bytes()
  worst=MC[cost]
 else:
  r=np.diff(np.log(v));n=len(r)
  for block in (12,24,48,96):
   rng=np.random.default_rng(20261202+block);m=math.ceil(n/block);vals=[]
   for _ in range(40):
    ix=(rng.integers(0,n-block+1,size=(100,m))[:,:,None]+np.arange(block)).reshape(100,-1)[:,:n]
    x=np.cumsum(r[ix],axis=1);x=np.c_[np.zeros(len(x)),x]
    vals.extend((1-np.exp(x-np.maximum.accumulate(x,axis=1))).max(axis=1))
   a=np.array(vals);out[str(block)]={'paths':4000,'p95':float(np.quantile(a,.95)*100),'breach60':int((a>=.6).sum())}
  worst=max(z['p95'] for z in out.values());new_paths=16000
 freq=s['AcceptedBaskets']/12
 gates={'profit':s['EndingBalance']>1000000,'dd':s['MaxEquityDDPct']<60,'mc':worst<60,'margin':s['MaxObservedMarginPct']<=50,'frequency':freq>=15}
 result={'classification':'Actual isolated 2020 CP33 symbol stress-cap diagnostic, reused training history; not continuous $100 or independent OOS; MC sampled equity not market paths','arm':arm,'cost':cost,'receipt_sha256':sha(p),'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'baskets':s['AcceptedBaskets'],'frequency':freq,'orders':s['Orders'],'fills':g['accepted'],'ledger_residual':residual,'preflight':{k:g[k] for k in ('preflightCalls','preflightReduced','preflightBlocked','denied')},'mc':out,'mc_worst':worst,'marks':len(v),'gates':gates,'all_numeric_gates':all(gates.values()),'new_mc_paths':new_paths}
 with (d/'symbol_train_audit.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('arm',choices=('CONTROL','SYMBOL05','SYMBOL06','SYMBOL08'));p.add_argument('cost',type=int,choices=(1,2));a=p.parse_args();print(json.dumps(audit(a.arm,a.cost),indent=2))
