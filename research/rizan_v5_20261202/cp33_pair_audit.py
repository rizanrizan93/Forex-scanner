#!/usr/bin/env python3
"""CP33 paired terminal ledger attribution, not causal ablation or Monte Carlo.
Only validated terminal receipts with same cost, cutoff, continuous wallet and
instrument universe are accepted. Reuse original native MC audits separately.
"""
import argparse, collections, gzip, hashlib, json, math
from pathlib import Path

EXPECTED_CUTOFF='2026-11-13T03:00:00Z'
SYMBOLS={'XAUUSD','EURUSD','BTCUSD'}

def require(ok, why):
    if not ok: raise ValueError(why)

def read(p):
    with gzip.open(p,'rt') as f: data=json.load(f)
    with p.open('rb') as f: h=hashlib.file_digest(f,'sha256').hexdigest()
    return data,h

def extract(r):
    s=r['Summary']; c=s['cfg']; a=r['Annual']; orders=r['OrderLedger']; baskets=r['Ledger']
    require(s['ActualCutoff']==EXPECTED_CUTOFF and c['LastYear']==2026,'not full terminal cutoff')
    require(c['Cost'] in (1,2) and c['Leverage']==200 and all(c[x] for x in ('Xau','Eur','Btc')) and not c['Adverse'] and not c['Bypass'],'wrong control')
    require(s['TotalContributions']==100 and not r['CashFlows'] and a[0]['Start']==100,'not continuous $100 wallet')
    require(s['ClockMonotonic'] and not s['ErrorCount'] and not s['Quarantined'] and not s['AccountingBlock'] and not r['Errors'] and not r['Open'] and not s['OpenPositions'],'invalid terminal state')
    require([x['Year'] for x in a]==list(range(2012,2027)) and all(x['Deposits']==0 for x in a),'annual ledger incomplete')
    require(all(math.isclose(a[i]['End'],a[i+1]['Start'],abs_tol=.01,rel_tol=1e-12) for i in range(len(a)-1)),'annual continuity')
    require(math.isclose(a[-1]['End'],s['EndingBalance'],abs_tol=.01,rel_tol=1e-12),'annual terminal balance')
    require(len(baskets)==s['Baskets'],'basket ledger count mismatch')
    require(len(orders)<=s['Orders'],'more fills than requests')
    res=100+math.fsum(x['NetProfit'] for x in orders)-s['EndingBalance']
    require(abs(res)<max(.01,abs(s['EndingBalance'])*1e-10),'order ledger reconciliation')
    groups=collections.defaultdict(lambda: {'fills':0,'volume_units':0.,'gross_profit':0.,'commissions_signed':0.,'swap_signed':0.,'net_profit':0.,'abs_entry_notional_unconverted':0.})
    bcounts=collections.Counter(); accepted=collections.Counter(); origins=collections.Counter()
    for x in orders:
        sym=x['SymbolName']; require(sym in SYMBOLS and x['EntryTime']<=x['ClosingTime'],'invalid order')
        # Realized P&L belongs to close year. Notional/volume are for same-symbol comparisons only.
        key=(int(x['ClosingTime'][:4]),sym); g=groups[key]
        g['fills']+=1; g['volume_units']+=x['VolumeInUnits']; g['gross_profit']+=x['GrossProfit']; g['commissions_signed']+=x['Commissions']; g['swap_signed']+=x['Swap'];g['net_profit']+=x['NetProfit'];g['abs_entry_notional_unconverted']+=abs(x['VolumeInUnits']*x['EntryPrice'])
    for x in baskets:
        key=(int(x['Exit'][:4]),x['Symbol']); require(key[1] in SYMBOLS,'invalid basket')
        bcounts[key]+=1
        if x['AcceptedChildren']>0:
            accepted[key]+=1;origins[(key[0],key[1],x.get('Origin','UNKNOWN'))]+=1
    require(sum(accepted.values())==s['AcceptedBaskets'],'accepted basket count mismatch')
    require(all(math.isfinite(v) for g in groups.values() for v in g.values()),'nonfinite aggregate')
    year_symbol=[]
    for year in range(2012,2027):
        for sym in sorted(SYMBOLS):
            k=(year,sym);g=groups[k]
            year_symbol.append({'year':year,'symbol':sym,**g,'baskets':bcounts[k],'accepted_baskets':accepted[k], 'fills_per_accepted_basket':g['fills']/accepted[k] if accepted[k] else None})
    return {'cost':c['Cost'],'cutoff':s['ActualCutoff'],'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'pf':s['PF'],'requests':s['Orders'],'fills':len(orders),'baskets':s['AcceptedBaskets'],'baskets_month':s['AcceptedBaskets']/179,'growth_baskets_month_2020_2026':sum(v for k,v in accepted.items() if k[0]>=2020)/83,'peak_positions':r['Diagnostics']['MaximumSimultaneousPositions'],'ledger_residual':res,'annual':a,'year_symbol':year_symbol,'origin_counts':[{'year':y,'symbol':sym,'origin':o,'baskets':n} for (y,sym,o),n in sorted(origins.items())]}

def compare(a,b):
    require(a['cost']==b['cost'] and a['cutoff']==b['cutoff'],'different cost/cutoff')
    rows=[]
    for x,y in zip(a['year_symbol'],b['year_symbol'],strict=True):
        require((x['year'],x['symbol'])==(y['year'],y['symbol']),'year/symbol mismatch')
        rows.append({'year':x['year'],'symbol':x['symbol'],'net_profit_delta':y['net_profit']-x['net_profit'],'fills_delta':y['fills']-x['fills'],'accepted_baskets_delta':y['accepted_baskets']-x['accepted_baskets'],'volume_units_ratio':y['volume_units']/x['volume_units'] if x['volume_units'] else None})
    return {'balance_ratio':b['balance']/a['balance'] if a['balance'] else None,'annual_end_balance_ratio':[{'year':x['Year'],'ratio':y['End']/x['End'] if x['End'] else None} for x,y in zip(a['annual'],b['annual'],strict=True)],'year_symbol_deltas':rows}

def main():
    p=argparse.ArgumentParser();p.add_argument('reference',type=Path);p.add_argument('candidate',type=Path);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    r,rh=read(args.reference);a=extract(r);del r
    r,ch=read(args.candidate);b=extract(r);del r
    out={'classification':'paired terminal ledger diagnostic, not causal component effect; per-year close-year assignment can split baskets; origin coverage differs across runtimes','reference_sha256':rh,'candidate_sha256':ch,'reference':a,'candidate':b,'comparison':compare(a,b)}
    with args.out.open('x') as f:json.dump(out,f,indent=2,allow_nan=False);f.write('\n')
if __name__=='__main__':main()
