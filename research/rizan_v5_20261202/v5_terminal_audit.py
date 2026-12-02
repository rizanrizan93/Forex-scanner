#!/usr/bin/env python3
"""Audit terminal V5 native receipts. Bootstrap sampled equity, not price paths."""
import argparse, collections, gzip, hashlib, heapq, json, math
from pathlib import Path
import numpy as np
def audit(path, initial, months, max_positions=None):
    with gzip.open(path,'rt') as f: j=json.load(f)
    s=j['Summary']; d=j['Diagnostics']; g=path.parent/'receipt.json.v5_gate.json'
    gate=json.loads(g.read_text()) if g.exists() else None
    orders=j['OrderLedger']; pnl=math.fsum(x['NetProfit'] for x in orders)
    res=s['EndingBalance']-initial-sum(x['Amount'] for x in j['CashFlows'])-pnl
    active=[]; peak=0; peaks=collections.Counter(); counts=collections.Counter()
    for idx,x in sorted(enumerate(orders),key=lambda p:(p[1]['EntryTime'],p[0])):
        at=x['EntryTime'];close=x['ClosingTime'];sym=x['SymbolName'];assert close>=at
        while active and active[0][0]<=at:
            _,_,sy=heapq.heappop(active);counts[sy]-=1
        if close==at:continue
        heapq.heappush(active,(close,idx,sym));counts[sym]+=1
        peak=max(peak,len(active));peaks[sym]=max(peaks[sym],counts[sym])
    v=np.array([x['Equity'] for x in j['EquityCurve']],dtype=float)
    if v[0]!=initial:v=np.r_[initial,v]
    if v[-1]!=s['EndingEquity']:v=np.r_[v,s['EndingEquity']]
    mc={}
    if len(v)>97 and np.all(np.isfinite(v)) and np.all(v>0):
        r=np.diff(np.log(v));n=len(r)
        for block in (12,24,48,96):
            rng=np.random.default_rng(20261202+block);m=math.ceil(n/block);vals=[]
            for k in range(0,4000,100):
                ix=(rng.integers(0,n-block+1,size=(100,m))[:,:,None]+np.arange(block)).reshape(100,-1)[:,:n]
                x=np.cumsum(r[ix],axis=1);x=np.c_[np.zeros(len(x)),x]
                dd=1-np.exp(x-np.maximum.accumulate(x,axis=1));vals.extend(dd.max(axis=1))
            a=np.array(vals);mc[str(block)]={'paths':4000,'P95DDPct':float(np.quantile(a,.95)*100),'P50DDPct':float(np.quantile(a,.5)*100),'breach60':int((a>=.6).sum())}
    mc95=max((x['P95DDPct'] for x in mc.values()),default=None)
    b=s['AcceptedBaskets']; checks={'profitable':s['EndingBalance']>initial,'dd_lt_60':s['MaxEquityDDPct']<60,'mc_p95_lt_60':mc95 is not None and mc95<60,'margin_le_50':s['MaxObservedMarginPct']<=50+1e-8,'frequency_ge_15':b/months>=15,'zero_errors':not j['Errors'] and s['ErrorCount']==0,'zero_cashflows':not j['CashFlows'] and s['TotalContributions']==initial,'no_open_end':not j['Open'] and s['OpenPositions']==0,'no_quarantine':not s['Quarantined'],'no_unresolved':gate is None or gate['Unresolved']==0,'ledger_reconciled':abs(res)<=max(.0001,abs(s['EndingBalance'])*1e-10)}
    if max_positions is not None: checks['positions_within_explicit_limit']=d['MaximumSimultaneousPositions']<=max_positions
    return {'case':path.parent.name,'raw_sha256':hashlib.file_digest(path.open('rb'),'sha256').hexdigest(),'cutoff':s['ActualCutoff'],'initial':initial,'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'pf':s['PF'],'accepted_baskets':b,'months':months,'basket_per_month':b/months,'requests':s['Orders'],'filled_orders':len(orders),'max_positions':d['MaximumSimultaneousPositions'],'ledger_interval_peak':peak,'symbol_peaks':dict(peaks),'ledger_residual':res,'checks':checks,'all_numeric_checks_pass':all(checks.values()),'gate':gate,'marks':len(v),'mc':mc,'mc_p95_max':mc95,'annual':j.get('Annual')}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--initial',type=float,required=True);p.add_argument('--months',type=int,required=True);p.add_argument('--max-positions',type=int,default=None,help='Optional verified/account limit; omit for uncapped research');p.add_argument('--out',required=True);p.add_argument('paths',nargs='+');a=p.parse_args()
    results=[audit(Path(f),a.initial,a.months,a.max_positions) for f in a.paths]
    Path(a.out).write_text(json.dumps({'classification':'actual terminal native replay and sampled-equity bootstrap','paths':sum(sum(v['paths'] for v in x['mc'].values()) for x in results),'results':results},indent=2)+'\n')
