"""Summarize and independently reconcile actual runner output, never invented scores."""
import argparse,hashlib,json,math,collections
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--inputs',type=Path,required=True);p.add_argument('--stopout',type=float);a=p.parse_args()
def digest(f):return hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def extract(f,canonical,year):
    d=json.loads(f.read_text());r=d['result'];s=r['Summary'];m=d['metrics'];di=r['Diagnostics'];f0=f.stem.split('-');initial=int(f0[1]);cost=int(f0[2][:-1]);deposits=sum(x['Amount'] for x in r['CashFlows']);pnl=sum(t['Pnl'] for t in r['Ledger']);ordpnl=sum(t['NetProfit'] for t in r['OrderLedger']);bal=s['EndingBalance'];tol=max(1e-6,abs(bal)*1e-10)
    check={'contribution':abs(initial+deposits-100)<1e-9,'cash_conservation':abs(initial+deposits+pnl-bal)<=tol,'order_ledger_conservation':abs(initial+deposits+ordpnl-bal)<=tol,'settled_cash_reconciles':abs(r['AdaptiveAudit']['SettledBalance']-bal)<=tol,'deposit_count':len(r['CashFlows'])==(1 if initial==50 else 0),'leverage':s['BtcLeverage']==50,'closed_ledger_count':len(r['OrderLedger']),'zero_open_after_terminal':s['OpenPositions']==0}
    level=di.get('MinimumMarginLevelPct')
    if isinstance(level,(int,float)) and not math.isfinite(level):level=None
    checks=[v for k,v in check.items() if k!='closed_ledger_count']
    return {'year':year,'canonical_inputs':canonical,'initial':initial,'deposit':deposits,'cost':cost,'birth':d['birth'],'cutoff':d['until'],'ending_balance_usd':bal,'trading_pnl_usd':bal-initial-deposits,'floating_dd_pct':s['MaxEquityDDPct'],'cashflow_adjusted_dd_pct':s['CashFlowAdjustedMaxDDPct'],'minimum_equity_usd':s['MinimumEquity'],'maximum_observed_margin_pct':s['MaxObservedMarginPct'],'minimum_margin_level_pct':level,'broker_stopout_level_pct':a.stopout,'stopout_threshold_crossed_in_model':None if level is None or a.stopout is None else level<=a.stopout,'stopout_liquidation_implemented':di.get('StopOutPolicyImplemented'),'maximum_simultaneous_symbols':di.get('MaximumSimultaneousSymbols'),'baskets':s['Baskets'],'orders_requested':s['Orders'],'orders_closed':len(r['OrderLedger']),'closed_orders_by_symbol':dict(collections.Counter(h['SymbolName'] for h in r['OrderLedger'])),'portfolio_budget_blocks':s.get('PortfolioBudgetBlocks'),'maximum_peak_equity_usd':di.get('PeakEquity'),'drawdown_unrecovered_at_cutoff':di.get('UnrecoveredAtEnd'),'rejected_requests':m['RejectedRequests'],'terminal_closes':s['TerminalForcedCloses'],'errors':s['ErrorCount'],'quarantined':s['Quarantined'],'selector_switch_count':len(r['CP220F']['Switches']),'selector_mode_end':r['CP220F']['Mode'],'deposits':r['CashFlows'],'validation':check,'reconciled':all(checks),'receipt_sha256':digest(f)}
canonical=[];initial=[]
# Independent completed-year receipts only, prioritizing unchanged canonical runner.
for f in sorted((a.root/'pilot-2026-2month').glob('F3M106-*.json')):
 try:initial.append(extract(f,False,2026))
 except (json.JSONDecodeError,KeyError,TypeError) as e:print('INCOMPLETE_OR_INVALID',f,e)
for year in range(2012,2027):
 folders=[a.root/'canonical-2026'] if year==2026 else [a.root/name/str(year) for name in ('rolling-matrix','rolling-extra','rolling-extra-2','rolling-grid')]
 for folder in folders:
  files=sorted(folder.glob('F3M106-*.json'))
  if len(files)!=4 or not (folder/'selector-evidence.json').exists():continue
  try:
   rows=[extract(f,True,year) for f in files]
   runner='grid_diagnostic' if 'rolling-grid' in folder.resolve().parts else 'original_rolling'
   for row in rows:row['runner_variant']=runner
   canonical.extend(rows);break
  except (json.JSONDecodeError,KeyError,TypeError) as e:print('INCOMPLETE_OR_INVALID',folder,e)
status=[]
for name in ('rolling-matrix','rolling-extra','rolling-extra-2','rolling-grid'):
 progress=a.root/name/'progress.json'
 if progress.exists():
  try:
   status.extend(dict(row,runner=name) for row in json.loads(progress.read_text()))
  except json.JSONDecodeError:pass
# Parallel diagnostic jobs may write different progress.json snapshots into one output folder; retain run log terminal messages.
for log in sorted(a.root.glob('*.log')):
 try:
  for line in log.open():
   if line.startswith('YEAR_RESULT '):
    row=json.loads(line[len('YEAR_RESULT '):]);row['runner']=log.stem
    if row not in status:status.append(row)
 except (UnicodeDecodeError,json.JSONDecodeError):pass
static=a.root/'F3M106_STATIC_CONTRACT_CONTROL_2026.json'
static_control=json.loads(static.read_text()) if static.exists() else None
summary={'classification':'NATIVE_HISTORICAL_OHLC_RESEARCH_NOT_LIVE_CERTIFICATION','engine':'F3M106 checkpoint + research-only harness','canonical_input_hashes':json.loads(a.inputs.read_text()),'pilot_build_run':50651057791,'rolling_build_run':50653157119,'cost_model':'Native commissions and slip 1x/2x; archived XAU spread, fixed EUR/BTC model; not observed broker tick/spread history','effective_leverage':{'EURUSD':200,'XAUUSD':200,'BTCUSD':50},'single_wallet_per_arm':True,'margin_admission_cap_pct':50,'funding_schedule':'50 at start + 50 after 1 calendar month; 100 comparator','no_real_orders':True,'provisional_uncorrected_timezone_pilot':initial,'canonical_results':canonical,'rolling_progress':status,'static_contract_control_2026':static_control,'grid_diagnostic_build_run':50655213966,'completed_canonical_arms':len(canonical),'expected_arms':60,'limits':['Canonical A4 input hashes verified; native historical OHLC results are not exact cTrader tick/broker parity','Margin uses nominal effective 200/200/50 and provided minimum/step; actual observed BTC pip size and maximum volume differ from stub; isolated static contract sensitivity control 2026 reported separately','The 2012–2021 starts regenerate causal input from archived origin without a certified cloud checkpoint; BTC data absent before 2019','Actual broker stop-out liquidation not modeled; margin-level threshold comparison only','Historical fee/spread/slip assumptions not actual FP Markets transactions','Monte Carlo P95 not qualified','Terminal liquidation, if any, occurs at test cutoff only, not annual reset'],'data_not_published':True}
a.out.write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
print('COMPLETE',len(canonical),'of 60; reconciled',sum(x['reconciled'] for x in canonical))
for row in canonical:print(row['year'],row['initial'],row['cost'],round(row['ending_balance_usd'],2),round(row['cashflow_adjusted_dd_pct'],2),row['reconciled'])
