import csv
import gzip
import json
import math
from collections import Counter, defaultdict
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

root = Path(__file__).parent
output = root.parent / 'RIZAN_NATIVE_REPLAY_REPORT'
output.mkdir(exist_ok=True)
symbols = ('EURUSD', 'XAUUSD', 'BTCUSD')
wib=timezone(timedelta(hours=7))

def month_wib(timestamp):
    at=datetime.fromisoformat(timestamp.replace('Z','+00:00'))
    if at.tzinfo is None:
        at=at.replace(tzinfo=timezone.utc)
    return at.astimezone(wib).strftime('%Y-%m')


def monte_carlo(marks, cutoff, block_size):
    # Retain the ordered hourly equity path inside each sampled day.
    paths = defaultdict(list)
    for mark in marks:
        paths[mark['At'][:10]].append(mark['Equity'])
    previous = 100.0
    days = []
    day = date(2012, 1, 1)
    while day <= cutoff:
        equity = paths.get(day.isoformat(), [previous])
        relative = np.log(np.asarray(equity) / previous)
        peaks = np.maximum.accumulate(np.r_[0.0, relative])[1:]
        days.append((relative[-1], max(0., relative.max()), min(0., relative.min()), np.min(relative-peaks)))
        previous = equity[-1]
        day += timedelta(days=1)
    change, high, low, internal = np.asarray(days).T
    rng = np.random.default_rng(20261129 + block_size)
    balances, drawdowns = [], []
    for _ in range(1000):
        idx = ((rng.integers(0,len(days),size=(math.ceil(len(days)/block_size),1)) + np.arange(block_size)) % len(days)).ravel()[:len(days)]
        base = np.r_[0.,np.cumsum(change[idx])[:-1]]
        incoming_peak = np.maximum.accumulate(np.r_[0.,base+high[idx]])[:-1]
        decline = min(np.min(base+low[idx]-incoming_peak),np.min(internal[idx]))
        balances.append(100*np.exp(base[-1]+change[idx[-1]]))
        drawdowns.append(100*(1-np.exp(decline)))
    return {'blockDays':block_size,'paths':1000,'endP05P50P95':np.percentile(balances,[5,50,95]).tolist(),
            'ddP05P50P95':np.percentile(drawdowns,[5,50,95]).tolist(),'ddAtLeast60Pct':100*np.mean(np.asarray(drawdowns)>=60)}

regime_history={}
for sym in symbols:
    file=root/'regimes'/f'{sym}.csv'
    if file.exists():
        with file.open() as stream:
            pairs=[(datetime.fromisoformat(row['time']).timestamp(), row['regime']) for row in csv.DictReader(stream)]
        regime_history[sym]=list(zip(*pairs))

all_results = []
monthly = []
for folder in ('receipts','continuous_b1','continuous_b2'):
    results = root/folder/'results.json'
    if not results.exists():
        continue
    for record in json.loads(results.read_text()):
        with gzip.open(record['File'],'rt') as src:
            receipt=json.load(src)
        s=receipt['Summary']
        cutoff=date.fromisoformat(s['ActualCutoff'][:10])
        ledger=receipt['Ledger']
        executed=[t for t in ledger if t['AcceptedChildren']>0]
        residual=100+math.fsum(t['Pnl'] for t in ledger)-s['EndingBalance']
        assert abs(residual)<.05 and s['TotalContributions']==100 and len(executed)==s['AcceptedBaskets']
        assert s['OpenPositions']==0 and not receipt['Errors'] and not s['AccountingBlock'] and not s['Quarantined']
        assert not any(receipt['BtcResearchStatus'].values())
        entries=Counter((month_wib(t['Entry']),t['Symbol']) for t in executed)
        exits=Counter((month_wib(t['Exit']),t['Symbol']) for t in executed)
        fills=Counter((month_wib(t['EntryTime']),t['SymbolName']) for t in receipt['OrderLedger'])
        pnls=defaultdict(float)
        for t in ledger:
            pnls[month_wib(t['Exit'])]+=t['Pnl']
        months=[f'{year:04d}-{month:02d}' for year in range(2012,cutoff.year+1) for month in range(1,13) if (year,month)<=(cutoff.year,cutoff.month)]
        samples=defaultdict(list)
        for mark in receipt['EquityCurve']:
            samples[month_wib(mark['At'])].append(mark)
        balance=100.
        counts=[]
        for m in months:
            opened=sum(entries[m,sym] for sym in symbols)
            closed=sum(exits[m,sym] for sym in symbols)
            counts.append(opened)
            balance+=pnls[m]
            marks=samples[m]
            monthly.append(dict(profile=record['Profile']['Id'],path=record['Path'],cost=record['Cost'],month_wib=m,
                                partial_month=m==months[-1], baskets_open=opened,baskets_closed=closed,
                                eur_entries=entries[m,'EURUSD'],xau_entries=entries[m,'XAUUSD'],btc_entries=entries[m,'BTCUSD'],
                                child_fills=sum(fills[m,sym] for sym in symbols),net_pnl_usd=round(pnls[m],6),
                                ledger_balance_usd=round(balance,6),
                                equity_last_sample_usd=marks[-1]['Equity'] if marks else '',
                                cumulative_floating_dd_pct_at_last_sample=marks[-1]['DD'] if marks else ''))
        phase={}
        for label, selected in [('2012–2018',counts[:84]),('2019–cutoff',counts[84:]),('all',counts)]:
            phase[label]=dict(months=len(selected),entries=sum(selected),average=float(np.mean(selected)),
                              median=float(np.median(selected)),zero=sum(n==0 for n in selected),
                              atLeast15=sum(n>=15 for n in selected),p10=float(np.percentile(selected,10)),max=max(selected))
        breakdown=defaultdict(list)
        for trade in executed:
            sym=trade['Symbol']
            if sym not in regime_history:
                continue
            times, labels=regime_history[sym]
            at=datetime.fromisoformat(trade['Entry'].replace('Z','+00:00')).timestamp()
            i=bisect_right(times,at)-1
            regime=labels[i] if i>=0 and at-times[i]<=43200 else 'Warmup'
            breakdown[sym,regime,trade.get('Origin','unknown'), '2012–2018' if trade['Entry'][:4]<'2019' else '2019–cutoff'].append(trade)
        regime_stats=[]
        for (sym,regime,family,period),trades in sorted(breakdown.items()):
            positive=sum(max(t['Pnl'],0) for t in trades)
            negative=sum(max(-t['Pnl'],0) for t in trades)
            returns=[t['Pnl']/t['ReferenceBalance'] for t in trades if t['ReferenceBalance']>0]
            gains=sum(max(x,0) for x in returns)
            losses=sum(max(-x,0) for x in returns)
            regime_stats.append(dict(avgReferenceBalanceReturnPct=100*np.mean(returns) if returns else None,
                                     normalizedPF=gains/losses if losses else None,symbol=sym,regime=regime,family=family,period=period,baskets=len(trades),
                                     winPct=100*sum(t['Pnl']>0 for t in trades)/len(trades),
                                     pnl=positive-negative,profitFactor=positive/negative if negative else None))
        peak=100.
        peak_at='2012-01-01T00:00:00Z'
        drawdown_sample=dict(pct=0.,peakAt=peak_at,troughAt=peak_at,recoveryAt=None)
        for mark in receipt['EquityCurve']:
            equity,at=mark['Equity'],mark['At']
            if equity>=peak:
                peak,peak_at=equity,at
            dd=100*(1-equity/peak)
            if dd>drawdown_sample['pct']:
                drawdown_sample=dict(pct=dd,peakAt=peak_at,troughAt=at,peak=peak,trough=equity,recoveryAt=None)
            if not drawdown_sample['recoveryAt'] and at>drawdown_sample['troughAt'] and equity>=drawdown_sample.get('peak',100):
                drawdown_sample['recoveryAt']=at
        summary=dict(profile=record['Profile']['Id'],path=record['Path'],cost=record['Cost'],cutoff=str(cutoff),cutoffUTC=s['ActualCutoff'],
                     balance=s['EndingBalance'],floatingDD=s['MaxEquityDDPct'],closedDD=s['MaxClosedDDPct'],
                     basketCount=len(executed),childFills=len(receipt['OrderLedger']),rejectedBaskets=s['RejectedFillBaskets'],
                     budgetBlocks=s['PortfolioBudgetBlocks'],marginPct=s['MaxObservedMarginPct'],
                     first1000=s['FirstBalanceEquity1000'],bootstrap=receipt['SeedAudit'],cashResidual=residual,phase=phase,
                     annual=receipt['Annual'],regimeAttribution=regime_stats,hourlyWorstEpisode=drawdown_sample,
                     instrument={sym:{'baskets':sum(t['Symbol']==sym for t in executed),
                                      'pnl':math.fsum(t['Pnl'] for t in ledger if t['Symbol']==sym)} for sym in symbols},
                     targetChecks=dict(endingUSD10B=s['EndingBalance']>=1e10,floatingDDBelow60=s['MaxEquityDDPct']<60,
                                       averageBasketAtLeast15=phase['all']['average']>=15),
                     mc=[monte_carlo(receipt['EquityCurve'],cutoff,b) for b in (20,60)])
        all_results.append(summary)
        print(json.dumps({k:v for k,v in summary.items() if k not in ('annual','regimeAttribution','bootstrap')},ensure_ascii=False))
if monthly:
    with (output/'basket_per_bulan.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(monthly[0]))
        writer.writeheader()
        writer.writerows(monthly)
    regime_rows=[dict(profile=r['profile'],path=r['path'],cost=r['cost'],**entry)
                 for r in all_results for entry in r['regimeAttribution']]
    if regime_rows:
        with (output/'atribusi_rezim.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(regime_rows[0]))
            writer.writeheader()
            writer.writerows(regime_rows)
    (output/'hasil_replay.json').write_text(json.dumps(all_results,indent=2,ensure_ascii=False))
