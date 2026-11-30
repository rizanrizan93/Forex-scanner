"""Audit independent 8962 prefix receipts and compare with the unfinished full B1."""
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path

YEAR_STOP = "2019-01-01"
ARCHIVE = {2012:652.8789999999261,2013:3482.343499999465,2014:14866.069499997633,2015:69340.58849999095,2016:147660.15899995563,2017:185206.73399993675,2018:155096.7099998985}
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def audit(f):
    with (gzip.open(f,'rt') if f.suffix=='.gz' else f.open()) as h:
        a=json.load(h)
    s,l=a['Summary'],a['Ledger']
    filled=sum(x['AcceptedChildren']>0 for x in l)
    pnl=math.fsum(x['Pnl'] for x in l)
    residual=100+pnl-s['EndingBalance']
    assert filled==s['AcceptedBaskets'] and len(l)==s['Baskets']
    assert s['TotalContributions']==100 and not a['CashFlows']
    assert abs(residual)<.05 and not a['Errors']
    assert all(not s[k] for k in ('ErrorCount','OpenPositions','Quarantined','AccountingBlock'))
    assert not any(a['BtcResearchStatus'].values())
    assert '2018-12-31' in s['ActualCutoff']
    assert not a['SeedAudit']['GrowthEnabled']
    assert all('2012-01-01'<=x['Entry']<=x['Exit']<=s['ActualCutoff'] for x in l)
    years={x['Year']: {k:x[k] for k in ('Start','End','AnnualEquityDDPct','Baskets')} for x in a['Annual']}
    y2018={}
    for row in l:
        if row['Exit'].startswith('2018'):
            name=str(row.get('Symbol','unknown'))
            n, ps=y2018.setdefault(name,[0,[]])
            y2018[name][0]+=row['AcceptedChildren']>0
            ps.append(row['Pnl'])
    return dict(receipt_sha256=sha(f),actual_cutoff=s['ActualCutoff'],ending_balance=s['EndingBalance'],
       contributions=s['TotalContributions'],floating_dd_pct=s['MaxEquityDDPct'],
       closed_dd_pct=next((s[k] for k in ('MaxClosedDDPct','MaxBalanceDDPct') if k in s),None),
       accepted_baskets=filled,baskets_per_month=filled/84,ledger_residual=residual,
       orders=s.get('Orders'),annual=years,
       pnl_2018_by_instrument={k:{'accepted_baskets':v[0],'net_pnl':math.fsum(v[1])} for k,v in y2018.items()})

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('full_attempt',type=Path)
    cli.add_argument('prefix_attempt',type=Path)
    args=cli.parse_args()
    full,pre=args.full_attempt,args.prefix_attempt
    def months(f):
        return [s for s in f.read_text().splitlines() if s.startswith('MONTH ')]
    fm=months(full/'b1'/'run.log')
    pm=months(pre/'b1'/'run_prefix.log')
    shared=[x for x in fm if x.split()[2]<YEAR_STOP]
    assert len(pm)==len(shared)==84 and pm==shared
    counts={}
    for asset in ('xau','eur'):
        name=f'fresh_{asset}_tape.json'
        prefix=[x for x in json.loads((full/name).read_text())['Signals'] if x['At'][:10]<YEAR_STOP]
        generated=json.loads((pre/name).read_text())['Signals']
        assert prefix==generated
        counts[asset.upper()]=len(generated)
    out=dict(classification='ACTUAL_NATIVE_CSHARP_SYNTHETIC_M1_2012_2018_PREFIX_ONLY',
      full_b1_terminal_receipt_present=any((full/'b1').glob('*cost1.json.gz')),
      full_b1_progress_count=len(fm),full_b1_last_progress=fm[-1],
      monthly_checkpoints_exact=len(pm),fresh_core_rows_exact=counts,
      caveat='Seed tapes were visibility-trimmed, not regenerated. No claim of independent out-of-sample tuning or a full 2012-2026 receipt.')
    for t in ('b1','b2'):
        cost=t[-1]
        candidates=list((pre/t).glob(f'*cost{cost}.json.gz'))
        assert len(candidates)==1,candidates
        out[t]=audit(candidates[0])
    assert all(abs(out['b1']['annual'][y]['End']-v)<.00001 for y,v in ARCHIVE.items())
    print(json.dumps(out,indent=2))
if __name__=='__main__':
    main()
