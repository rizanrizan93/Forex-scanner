"""Post-hoc static contract compatibility screen of actual completed order receipts.
Does not rerun the strategy, model dynamic margin tiers, or qualify real execution.
"""
import argparse,collections,json,math
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
contracts={'EURUSD':{'minimum':1000,'maximum':5000000,'step':1000},'XAUUSD':{'minimum':1,'maximum':2000,'step':1},'BTCUSD':{'minimum':.01,'maximum':10,'step':.01}}
rows=[]
for y in range(2012,2027):
 folders=[a.root/'canonical-2026'] if y==2026 else [a.root/n/str(y) for n in ('rolling-matrix','rolling-extra','rolling-extra-2','rolling-grid')]
 folder=next((p for p in folders if len(list(p.glob('F3M106-*.json')))==4 and (p/'selector-evidence.json').exists()),None)
 if folder is None:continue
 for f in sorted(folder.glob('F3M106-*.json')):
  ledger=json.loads(f.read_text())['result']['OrderLedger'];metrics={}
  for symbol,c in contracts.items():
   values=[o['VolumeInUnits'] for o in ledger if o['SymbolName']==symbol]
   invalid=[v for v in values if not math.isfinite(v) or v<c['minimum']-c['step']*1e-6 or v>c['maximum']+c['step']*1e-6 or abs(v-round(v/c['step'])*c['step'])>c['step']*1e-6]
   metrics[symbol]={'orders':len(values),'min_volume':min(values) if values else None,'max_volume':max(values) if values else None,'incompatible_orders':len(invalid),'examples':sorted(set(invalid))[:8]}
  rows.append({'year':y,'initial':int(f.stem.split('-')[1]),'cost':int(f.stem.split('-')[2][:-1]),'runner_variant':'grid_diagnostic' if 'rolling-grid' in folder.resolve().parts else 'original_rolling','symbols':metrics,'incompatible_orders':sum(v['incompatible_orders'] for v in metrics.values())})
report={'classification':'POSTHOC_STATIC_VOLUME_SCREEN_NOT_LIVE_BROKER_PARITY','broker_contract_audit':50653390768,'contracts':contracts,'completed_arms':len(rows),'arms_with_incompatible_orders':sum(r['incompatible_orders']>0 for r in rows),'rows':rows,'limitations':['Current static min/max/step only. Does not re-execute with actual broker contracts or model dynamic margin tiers, commission, spread, protection or stop-out.','A compatible order ledger does not prove identical sizing with the current maximums or dynamic margin; static-contract replay still required where sensitivity matters.']}
a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print('STATIC_CONTRACT_SCREEN',len(rows),'arms; incompatible',report['arms_with_incompatible_orders'])
for r in rows:
 if r['incompatible_orders']:print('REPLAY_REQUIRED',r['year'],r['initial'],r['cost'],r['incompatible_orders'])
