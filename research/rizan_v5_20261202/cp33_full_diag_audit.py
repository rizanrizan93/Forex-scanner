#!/usr/bin/env python3
"""Exact terminal diagnostic parity vs fresh CP17 control; no new MC for identical equity."""
import argparse,collections,hashlib,json
from pathlib import Path
from cp33_matched_basket_audit import small_object
from cp33_telemetry_audit import summarize
P=Path(__file__).resolve().parent
PIN={1:'e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca',2:'33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff'}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def monthly(p):return [x for x in p.read_text().splitlines() if x.startswith('MONTH ')]
def audit(arm,cost):
 d=P/f'runs/CP33_DIAGNOSTIC_{arm}_B{cost}';r=P/f'runs/CP33_CONTROL_CP17_B{cost}';n=f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz';p=d/n;q=r/n
 assert (d/'exit_code').read_text().strip()==(r/'exit_code').read_text().strip()=='0'
 assert sha(p)==sha(q)==PIN[cost]
 with p.open('rb') as a,q.open('rb') as b:
  while True:
   x,y=a.read(1048576),b.read(1048576);assert x==y
   if not x:break
 m=monthly(d/'native.log');assert m==monthly(r/'native.log') and len(m)==179
 s=small_object(p,'Summary');assert s['ActualCutoff']=='2026-11-13T03:00:00Z' and s['TotalContributions']==100 and s['cfg']['Cost']==cost and s['cfg']['Leverage']==200 and not s['ErrorCount'] and not s['OpenPositions'] and not s['Quarantined'] and not s['AccountingBlock']
 a=json.loads((r/'cp17_control_audit.json').read_text());assert a['raw_sha256']==a['mc']['raw_sha256']==PIN[cost] and a['exact_archived_receipt_parity'] and a['exact_archive_mc_parity']
 g=json.loads((d/'receipt.json.v5_gate.json').read_text());g0=json.loads((r/'receipt.json.v5_gate.json').read_text());assert {k:v for k,v in g.items() if not k.startswith('cp33')}==g0
 assert g['Unresolved']==0 and g['attempts']==g['accepted']+sum(g['denied'].values()) and g['attempts']==a['cp17']['requests'] and g['accepted']==a['cp17']['fills']
 o={'classification':'Full actual native exact CP17 byte and gate-counter parity; existing ledger and MC reused by identical receipt, no new candidate or MC','arm':arm,'cost':cost,'receipt_sha256':PIN[cost],'raw_byte_equal':True,'monthly_marks':len(m),'gate_exact_core_equal':True,'gate_sidecar_sha256':sha(d/'receipt.json.v5_gate.json'),'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'baskets':s['AcceptedBaskets'],'orders':g['attempts'],'fills':g['accepted'],'peak_positions':a['cp17']['peak_positions'],'ledger_residual':a['cp17']['ledger_residual'],'mc_worst_p95_reused':a['mc']['worst_p95'],'new_mc_paths':0}
 if arm=='TRACE':
  t=summarize(g);f=[x for x in t['exclusive_binding_masks'] if x['stage']=='PREFLIGHT'];assert sum(x['Calls'] for x in f)==g['preflightCalls'] and sum(x['Reduced'] for x in f)==g['preflightReduced'] and sum(x['Blocked'] for x in f)==g['preflightBlocked']
  counts=collections.Counter()
  for x in t['admission_counts']:counts.update(x['counts'])
  assert counts['ATTEMPT']==g['attempts'] and counts['ADMITTED']==g['accepted'] and counts['VISIBLE_FILL']==g['accepted']
  assert {k:v for k,v in counts.items() if k not in ('ATTEMPT','ADMITTED','VISIBLE_FILL')}==g['denied']
  group=collections.defaultdict(collections.Counter)
  for x in f:group[(x['symbol'],x['binding_mask'])].update({k:x[k] for k in ('Calls','Blocked','Reduced','RequestedUnits','ApprovedUnits')})
  o.update(telemetry_reconciled=True,preflight_by_symbol_mask=[{'symbol':k[0],'mask':k[1],**dict(v)} for k,v in sorted(group.items())],telemetry=t)
 else:assert not any(k.startswith('cp33') for k in g)
 with (d/'full_diag_audit.json').open('x') as f:json.dump(o,f,indent=2,allow_nan=False);f.write('\n')
 return {k:v for k,v in o.items() if k!='telemetry'}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('arm',choices=('INDEX','TRACE'));p.add_argument('cost',type=int,choices=(1,2));a=p.parse_args();print(json.dumps(audit(a.arm,a.cost),indent=2))
