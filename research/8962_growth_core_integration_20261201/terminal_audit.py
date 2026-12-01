#!/usr/bin/env python3
"""Audit a completed integrated 8962 B1 receipt. Reject partial replay by default."""
import argparse,gzip,hashlib,json,math,os
from pathlib import Path
from datetime import datetime
import numpy as np

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def audit(p, cutoff='2026-11-13T03:00:00Z', paths=4000):
    with gzip.open(p,'rt') as f:r=json.load(f)
    s=r['Summary'];cfg=s['cfg'];start=r['Annual'][0];annual={int(x['Year']):x for x in r['Annual']}
    assert datetime.fromisoformat(s['ActualCutoff'].replace('Z','+00:00'))==datetime.fromisoformat(cutoff.replace('Z','+00:00')), ('incomplete cutoff',s['ActualCutoff'])
    assert cfg['Name']=='INTEGRATE_early_normal_8962_B' and cfg['Cost']==1 and cfg['Leverage']==200
    assert start['Year']==2012 and start['Start']==100 and s['TotalContributions']==100 and not r['CashFlows']
    assert s['ClockMonotonic'] and not s['ErrorCount'] and not r['Errors'] and not s['Quarantined'] and not s['AccountingBlock']
    assert not s['OpenPositions'] and not r['Open'], 'terminal positions still open'
    assert s['BtcBaskets']>0 and r['SeedAudit']['GrowthEnabled']
    assert abs(annual[2018]['End']-1239039.2285)<.001 and abs(annual[2019]['End']-4302626.888802186)<.001
    assert r['SeedAudit']['GraduatedUtc']=='2019-06-20T07:15:00Z'
    assert len(r['OrderLedger'])==s['Orders'] and len(r['Ledger'])==s['Baskets']
    residual=100+math.fsum(o['NetProfit'] for o in r['OrderLedger'])-s['EndingBalance']
    assert abs(residual)<max(.05,abs(s['EndingBalance'])*1e-10),('order accounting',residual)
    e=np.array([x['Equity'] for x in r['EquityCurve']],dtype=float)
    assert len(e)>25 and np.all(np.isfinite(e)) and np.all(e>0)
    dr=np.diff(np.log(e));n=len(dr);block=24;rng=np.random.default_rng(10512);dd=[]
    for j in range(0,paths,100):
        count=min(100,paths-j)
        i=(rng.integers(0,max(1,n-block+1),size=(count,(n+block-1)//block))[:,:,None]+np.arange(block)).reshape(count,-1)[:,:n]
        v=np.cumsum(dr[i],axis=1);peak=np.maximum.accumulate(np.maximum(v,0),axis=1);dd.extend((1-np.exp(v-peak)).max(axis=1))
    final=cfg['LastYear']==2026 and cutoff=='2026-11-13T03:00:00Z'
    return dict(classification='COMPLETE_FULL_NATIVE_SYNTHETIC_M1_B1' if final else 'BOUNDED_AUDIT_TEST_NOT_FULL_REPLAY',cutoff=s['ActualCutoff'],balance=s['EndingBalance'],floating_dd_pct=s['MaxEquityDDPct'],closed_dd_pct=s['MaxClosedDDPct'],margin_pct=s['MaxObservedMarginPct'],terminal_forced_closes=s['TerminalForcedCloses'],pf=s['PF'],baskets=s['AcceptedBaskets'],baskets_per_month=s['AcceptedBaskets']/((cfg['LastYear']-2012)*12+int(cutoff[5:7])),orders=s['Orders'],btc_baskets=s['BtcBaskets'],minimum_equity=s['MinimumEquity'],missing_active_instrument_minutes=s['MissingActiveInstrumentMinutes'],ledger_residual=residual,receipt_sha256=digest(p),observed_dd_under_60=s['MaxEquityDDPct']<60,observed_margin_at_most_50=s['MaxObservedMarginPct']<=50,mc_paths=paths,mc_dd_p95_pct=float(np.percentile(dd,95)*100),mc_dd_ge60=int(np.count_nonzero(np.array(dd)>=.6)),mc_method='Moving-block bootstrap sampled equity log increments; not a new market path',annual=r['Annual'],seed=r['SeedAudit'],limitations=['Retrospective Phase A and 2019 splice; only D1 gate tested causal','Synthetic M1; not broker real ticks','B1 only; no independent OOS or market impact certification'])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('receipt',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--bounded-test',action='store_true');a=p.parse_args()
    result=audit(a.receipt,'2019-12-31T21:59:00Z' if a.bounded_test else '2026-11-13T03:00:00Z')
    tmp=a.output.with_suffix(a.output.suffix+'.tmp');tmp.write_text(json.dumps(result,indent=2)+'\n');os.replace(tmp,a.output);print(json.dumps({k:v for k,v in result.items() if k not in ('annual','seed')},indent=2))
