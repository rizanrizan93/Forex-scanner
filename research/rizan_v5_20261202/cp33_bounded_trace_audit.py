#!/usr/bin/env python3
"""Independent bounded TRACE/INDEX audit. No financial ablation or full gate waiver."""
import argparse,collections,hashlib,json,math
from pathlib import Path
from cp33_telemetry_audit import summarize
from cp33_matched_basket_audit import small_object
from cp33_drawdown_diagnostic import small_array
P=Path(__file__).resolve().parent
REF={1:'9c71799579a926bca56410cf59fb1c372f798a9c9300874d33cabe63fb7868e9',2:'41cae10d0eaf404a378c809ec3f8113e5e8bf5aa38e3f3b15a115c307ccf80a1'}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def audit(cost):
 root=P/'growth_train_2020/diagnostic';out={}
 for arm in ('INDEX','TRACE'):
  d=root/f'{arm}_B{cost}';p=d/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz';assert (d/'exit_code').read_text().strip()=='0' and sha(p)==REF[cost]
  s=small_object(p,'Summary');assert s['cfg']['Cost']==cost and s['cfg']['LastYear']==2020 and s['ActualCutoff']=='2020-12-31T21:59:00Z' and s['TotalContributions']==1000000 and not s['ErrorCount'] and not s['OpenPositions'] and not s['AccountingBlock'] and not s['Quarantined'];assert not small_array(p,'Errors') and not small_array(p,'CashFlows') and not small_array(p,'Open')
  g=json.loads((d/'receipt.json.v5_gate.json').read_text());ledger=small_array(p,'OrderLedger');residual=1000000+math.fsum(x['NetProfit'] for x in ledger)-s['EndingBalance'];assert abs(residual)<.01 and g['accepted']==len(ledger) and g['attempts']==s['Orders'] and g['Unresolved']==0 and g['attempts']==g['accepted']+sum(g['denied'].values())
  cfg=g['growthConfig'];assert cfg['SymbolStressCap']==.04 and cfg['PortfolioStressCap']==.10 and cfg['MarginCap']==.5 and cfg['Stress']==1.5 and cfg['UncappedPositions'] and cfg['PositionLimit'] is None
  result={'receipt_sha256':sha(p),'gate_sha256':sha(d/'receipt.json.v5_gate.json'),'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'baskets':s['AcceptedBaskets'],'orders':s['Orders'],'fills':len(ledger),'ledger_residual':residual,'gate':{k:v for k,v in g.items() if not k.startswith('cp33')}}
  if arm=='TRACE':
   r=summarize(g);e=r['exclusive_binding_masks'];f=[v for v in e if v['stage']=='PREFLIGHT'];assert sum(x['Calls'] for x in f)==g['preflightCalls'] and sum(x['Reduced'] for x in f)==g['preflightReduced'] and sum(x['Blocked'] for x in f)==g['preflightBlocked']
   counts=collections.Counter()
   for x in r['admission_counts']:counts.update(x['counts'])
   assert counts['ATTEMPT']==g['attempts'] and counts['ADMITTED']==g['accepted'] and counts['VISIBLE_FILL']==g['accepted']
   assert {k:v for k,v in counts.items() if k not in ('ATTEMPT','ADMITTED','VISIBLE_FILL')}==g['denied']
   group=collections.defaultdict(lambda:collections.Counter())
   for x in f:group[(x['symbol'],x['binding_mask'])].update({k:x[k] for k in ('Calls','Blocked','Reduced','RequestedUnits','ApprovedUnits')})
   result.update({'telemetry':r,'preflight_by_symbol_mask':[{'symbol':k[0],'mask':k[1],**dict(v)} for k,v in sorted(group.items())],'telemetry_reconciled_to_gate':True})
  out[arm]=result
 assert out['INDEX']['gate']==out['TRACE']['gate'],'gate counters not identical'
 out.update({'classification':'Actual isolated 2020 archive raw parity; trace reconciled to counters. Not full parity or candidate effect. $1m diagnostic wallet. No new MC for same equity path.','cost':cost,'raw_hash_equal':True,'gate_counters_equal':True})
 dest=root/f'paired_bounded_audit_B{cost}.json';dest.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');return {'file':str(dest),'sha256':sha(dest),'cost':cost,'balance':out['TRACE']['balance'],'dd':out['TRACE']['dd'],'ledger_residual':out['TRACE']['ledger_residual'],'preflight_by_symbol_mask':out['TRACE']['preflight_by_symbol_mask']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('cost',type=int,choices=(1,2));a=p.parse_args();print(json.dumps(audit(a.cost),indent=2))
