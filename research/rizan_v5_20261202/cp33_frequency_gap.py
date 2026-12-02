#!/usr/bin/env python3
"""Retrospective accounting of source timestamps versus accepted basket intervals.
No inference of missed profit; no causal filter attribution or candidate simulation.
"""
from pathlib import Path
from collections import Counter,defaultdict
import json,hashlib,datetime,statistics
from cp33_drawdown_diagnostic import small_array
from cp33_matched_basket_audit import small_object
P=Path(__file__).resolve().parent
START='2020-01-01T00:00:00Z'; END='2026-11-13T03:00:00Z'
SYMS=('XAUUSD','EURUSD','BTCUSD')
CASES={'V4_B1':'cd811f1eb142e6afdefad23b64df867cc5489a88a8df618a90aae9e79f0e6135','V4_B2':'98bd8509676efffa374c3658c5513abe6aa4a343c06919251431c8f16543088b','CP17_B1':'e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca','CP17_B2':'33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff'}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 paths={'XAUUSD':P/'runs/fresh_xau_tape.json','EURUSD':P/'runs/fresh_eur_tape.json','BTCUSD':P/'runs/CP33_CONTROL_CP17_B1/receipt.json.btc_signals.json'}
 t={}
 for sym,p in paths.items():
  j=json.loads(p.read_text());rows=j['Signals'] if sym!='BTCUSD' else list(j.values());rows=[r for r in rows if START<=r['At']<END];assert len({r['At'] for r in rows})==len(rows);t[sym]={r['At']:r for r in rows}
 months=[f'{y:04}-{m:02}' for y in range(2020,2027) for m in range(1,13) if (y,m)<=(2026,11)];assert len(months)==83
 results=[];misses={}
 for case,h in CASES.items():
  d=P/f'runs/CP33_CONTROL_{case}';p=d/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{case[-1]}.json.gz';assert sha(p)==h and (d/'exit_code').read_text().strip()=='0';s=small_object(p,'Summary');assert s['ActualCutoff']==END and s['TotalContributions']==100 and not s['ErrorCount'] and not s['OpenPositions'] and not s['Quarantined']
  l=small_array(p,'Ledger');assert len(l)==s['Baskets'];l=[x for x in l if x['AcceptedChildren']>0 and x['Entry']<END and x['Exit']>=START];a=[x for x in l if START<=x['Entry']<END];keys={(x['Symbol'],x['Entry']) for x in a};assert len(keys)==len(a)
  kcounts=Counter(x['Entry'][:7] for x in a);rows=[];cmonth=defaultdict(Counter);misses[case]={}
  for sym,tape in t.items():
   c=Counter();misses[case][sym]=set();offs=[]
   for at,signal in sorted(tape.items()):
    if (sym,at) in keys:tag='EXACT_ACCEPTED'
    else:
     misses[case][sym].add(at)
     # strictly earlier entries still open at signal time; ambiguous simultaneous entry excluded from flat
     opens=[x for x in l if x['Entry']<at<x['Exit']];equal=[x for x in l if x['Entry']==at or x['Exit']==at]
     tag='SAME_SYMBOL_ACTIVE' if any(x['Symbol']==sym for x in opens) else 'OTHER_SYMBOL_ACTIVE' if opens else 'TIMESTAMP_TIE' if equal else 'NO_RECORDED_ACTIVE_BASKET'
    c[tag]+=1;cmonth[at[:7]][(sym,tag)]+=1
   extras=[x for x in a if x['Symbol']==sym and x['Entry'] not in tape];assert c['EXACT_ACCEPTED']+len(extras)==sum(x['Symbol']==sym for x in a);assert sum(c.values())==len(tape)
   rows.append({'symbol':sym,'source_count':len(tape),'accepted_baskets':sum(x['Symbol']==sym for x in a),'accepted_without_exact_source_timestamp':len(extras),'counts':dict(c),'source_timestamp_exact_match_pct':100*c['EXACT_ACCEPTED']/len(tape)})
  monthly=[{'month':m,'accepted_baskets':kcounts[m],'shortfall_to_15':max(0,15-kcounts[m]),'unmatched_source_no_recorded_active':sum(cmonth[m][(s,'NO_RECORDED_ACTIVE_BASKET')] for s in SYMS)} for m in months]
  gap=max(0,15*len(months)-len(a));results.append({'case':case,'receipt_sha256':h,'accepted_growth_baskets':len(a),'frequency':len(a)/len(months),'aggregate_shortfall_to_average_15':gap,'months_below_15':sum(x['accepted_baskets']<15 for x in monthly),'sum_monthly_shortfalls':sum(x['shortfall_to_15'] for x in monthly),'source_matches':rows,'monthly':monthly})
 cross=[]
 for sym in SYMS:
  a,b=misses['V4_B1'][sym],misses['CP17_B1'][sym];c,d=misses['V4_B2'][sym],misses['CP17_B2'][sym];cross.append({'symbol':sym,'unmatched_in_all_four':len(a&b&c&d),'unmatched_v4_b1_cp17_b1':len(a&b),'unmatched_only_cp17_b1_vs_v4_b1':len(b-a),'unmatched_only_v4_b1_vs_cp17_b1':len(a-b)})
 out={'classification':'Actual archived source signal and terminal ledger timestamp accounting only. XAU base tape is not the complete native added-family tape; nonexact ledger entries not assigned to any family. NO_RECORDED_ACTIVE_BASKET means no accepted-basket interval or timestamp tie in retained ledger, not a broker account snapshot or admissible profitable entry. No missed P&L claim. The final November is partial; frequency denominator 83 as preregistered. No new replay or MC.','source_hashes':{k:sha(v) for k,v in paths.items()},'months':len(months),'results':results,'cross_control':cross}
 dest=P/'frequency_gap_actual.json';dest.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='results'}|{'results':[{k:v for k,v in r.items() if k!='monthly'} for r in results]},indent=2))
if __name__=='__main__':main()
