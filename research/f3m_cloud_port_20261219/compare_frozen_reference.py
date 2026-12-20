import json,sys
from pathlib import Path
root=Path(sys.argv[1]);ref=json.load(open(root/'frozen_reference_aggregates.json'));rows=[]
for year in range(2012,2027):
 for cost in (1,2):
  folders=[root/'canonical-2026'] if year==2026 else [root/name/str(year) for name in ('rolling-matrix','rolling-extra','rolling-extra-2','rolling-grid')]
  complete=next((f for f in folders if len(list(f.glob('F3M106-*.json')))==4 and (f/'selector-evidence.json').exists()),None)
  if complete is None:continue
  f=complete/f'F3M106-100-{cost}x.json'
  d=json.load(open(f))['result'];s=d['Summary'];sel=d['CP220F'];w=next((x for x in ref['warm'] if x['year']==year),None)
  if w:
   x=next(x for x in w['arms'] if x['cost']==cost);vals=(x['candidate'],x['floating_dd'],x['max_margin'],x['baskets'],x['switches']);label='frozen_warm_policy';exact_trace=sel['Switches']==x['switch_trace']
  else:
   x=next(z for z in ref['earlier'] if z['year']==year and z['cost']==cost);vals=(x['balance'],x['dd'],x['margin'],x['baskets'],x['switches']);label='earlier_native_policy_reference_only';exact_trace=None
  act=(s['EndingBalance'],s['MaxEquityDDPct'],s['MaxObservedMarginPct'],s['Baskets'],len(sel['Switches']))
  checks=[abs(a-b)<=max(1e-9,abs(b)*1e-12) for a,b in zip(act,vals)]
  rows.append({'year':year,'cost':cost,'reference_type':label,'runner_variant':'grid_diagnostic' if 'rolling-grid' in complete.resolve().parts else 'original_rolling','metrics':['ending_balance','floating_dd_pct','max_margin_pct','baskets','switch_count'],'reference':vals,'actual':act,'metric_matches':checks,'exact_switch_trace':exact_trace,'all_summary_metrics_match':all(checks)})
out={'classification':'FROZEN_WARM_CONTROL_AT_2023_2024_2026_AND_EARLIER_POLICY_COMPARISON_ELSEWHERE','limits':'Different approximate broker volume/margin assumptions and warm cohort rules can change outputs; metric equality is not identical event ledger or live parity. Earlier-policy comparisons are not parity gates.','rows':rows}
(root/'F3M106_FROZEN_REFERENCE_COMPARISON.json').write_text(json.dumps(out,indent=2)+'\n')
for a in rows:print(a['year'],a['cost'],a['reference_type'],a['actual'][0],a['reference'][0],a['all_summary_metrics_match'],a['exact_switch_trace'])
