#!/usr/bin/env python3
"""Verify a CP216 trace against a completed receipt and original frozen CP214A receipt.
Never use unsettled or unmatched records as paired training evidence.
"""
import argparse, collections, datetime as dt, gzip, hashlib, json, math, pathlib
p=argparse.ArgumentParser()
p.add_argument('--original',type=pathlib.Path,required=True)
p.add_argument('--receipt',type=pathlib.Path,required=True)
p.add_argument('--trace',type=pathlib.Path,required=True)
p.add_argument('--output',type=pathlib.Path,required=True)
a=p.parse_args()
old=json.load(gzip.open(a.original,'rt'));new=json.load(gzip.open(a.receipt,'rt'))
fields=['Summary','Ledger','OrderLedger','CashLedger','EquityCurve','Annual','Monthly','SeedAudit','CP214Audit']
parity={k:old[k]==new[k] for k in fields}
assert all(parity.values()),parity
rows=[json.loads(line) for line in a.trace.read_text().splitlines()]
assert [r['Seq'] for r in rows]==list(range(1,len(rows)+1))
assert rows[0]['Kind']=='header' and rows[-1]['Kind']=='terminal'
assert rows[-1]['Data']['Summary']==new['Summary']
counts=collections.Counter(r['Kind'] for r in rows)
filled={};settled={};intents={};protected=set()
for r in rows[1:-1]:
 d=r['Data'];k=r['Kind'];i=d.get('PositionId')
 if k=='seed_intent':
  assert d['Label'] not in intents and d['Module']>0 and d['Reference']>0 and d['Equity']>0
  intents[d['Label']]=d
 elif k=='fill':
  assert i not in filled and d['Balance']>0 and d['Equity']>0 and d['Volume']>0 and d['Margin']>=0
  assert all(math.isfinite(d[x]) for x in ('Balance','Equity','Volume','Margin','Entry','Fee'))
  if d['Label'].startswith('RZSEED|'):
   z=intents[d['Label']];assert z['Symbol']==d['Symbol'] and z['Side']==d['Side'] and z['At']<=d['At']
  filled[i]=d
 elif k=='protect':
  assert i in filled and i not in settled;protected.add(i)
 elif k=='settle':
  assert i in filled and i not in settled
  f=filled[i];assert d['At']>=f['At'] and d['Symbol']==f['Symbol'] and d['Label']==f['Label']
  assert math.isfinite(d['NetProfit']);settled[i]=d
assert set(filled)==set(settled)
def norm(f,d):
 return (f['Symbol'],f['Label'],f['At'],d['At'],'Buy' if f['Side']==1 else 'Sell',f['Entry'],d['Exit'],f['Volume'],d['NetProfit'])
def order(o):
 return (o['SymbolName'],o['Label'],o['EntryTime'],o['ClosingTime'],o['Side'],o['EntryPrice'],o['ExitPrice'],o['VolumeInUnits'],o['NetProfit'])
assert collections.Counter(norm(f,settled[i]) for i,f in filled.items())==collections.Counter(order(o) for o in new['OrderLedger'])
residual=abs(math.fsum(d['NetProfit'] for d in settled.values())-new['Summary']['TradingPnl']);assert residual<1e-6
seed_fills=[f for f in filled.values() if f['Label'].startswith('RZSEED|')]
report={'status':'PASS','parity':parity,'events':dict(counts),'seed_fills':len(seed_fills),'seed_modules':len({intents[f['Label']]['Module'] for f in seed_fills}),'positive_wallet_fills':len(filled),'matched_settlements':len(settled),'order_ledger_multiset_equal':True,'pnl_residual':residual,'ending':new['Summary']['EndingBalance'],'trace_sha256':hashlib.sha256(a.trace.read_bytes()).hexdigest(),'receipt_sha256':hashlib.sha256(a.receipt.read_bytes()).hexdigest(),'original_sha256':hashlib.sha256(a.original.read_bytes()).hexdigest(),'scope':'Executed order provenance only; no counterfactual donor performance or new strategy qualification.'}
a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
