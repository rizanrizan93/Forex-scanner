"""Reproduce published resamples with and without the inherited equity peak.
A conditional closed-cash simulation, not continuous R66 or native execution.
"""
import argparse, hashlib, json, math, zipfile
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from r66_handoff_sensitivity import EXPECTED, R9, R21, R28, load, mc, run

def paired(daily, cash, block, assumed_draw):
    start, end = date(2019, 1, 1), date(2026, 10, 9)
    start_cash, rng, a = cash, np.random.default_rng(301129 + block), []
    for i in range((end - start).days+1):
        v = daily.get((start + timedelta(days=i)).isoformat(), cash)
        assert v > 0 and cash > 0
        a.append(math.log(v / cash))
        cash = v
    arr = np.array(a)
    n = len(arr)
    dd_reset, dd_keep = [], []
    for _ in range(1000):
        idx = (rng.integers(0, n, size=(math.ceil(n/block), 1)) + np.arange(block)) % n
        seq = np.cumsum(arr[idx].ravel()[:n])
        reset_peak = np.maximum.accumulate(np.r_[0, seq])[1:]
        inherited_peak = np.maximum(reset_peak, -math.log1p(-assumed_draw))
        dd_reset.append(100*(1-np.exp(np.min(seq-reset_peak))))
        dd_keep.append(100*(1-np.exp(np.min(seq-inherited_peak))))
    a, b = np.array(dd_reset), np.array(dd_keep)
    assert np.all(b >= a)
    assert np.isclose(np.mean(a >= 60)*100, mc(daily,start_cash,block,301129+block)['ddAtLeast60Pct'])
    return dict(blockDays=block,resetBreaches=int((a>=60).sum()),
                inheritedBreaches=int((b>=60).sum()),addedBreaches=int(((b>=60)&(a<60)).sum()),
                percentile95Reset=float(np.percentile(a,95)),percentile95Inherited=float(np.percentile(b,95)))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path);p.add_argument('frozen',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args()
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==EXPECTED
    frozen=json.loads(args.frozen.read_text())
    profiles={**R9,'R21_PARTIAL':R21,'R28_PARTIAL':R28}
    with zipfile.ZipFile(args.archive) as z:
        inputs={c:load(z,c) for c in (1,2)}
    seed=frozen['initialUSD']; rows=[]
    for cand in frozen['selected']:
        for s in cand['scenarios']:
            c,d=s['cost'],s['assumedHandoffDD']
            result,daily=run(inputs[c],profiles[cand['profile']],c,seed,cand['guard'],cand['scale'],d)
            assert all(result[k]==s[k] for k in ('balance','closedDD','baskets'))
            for block in (20,60):
                m=paired(daily,seed,block,d)
                expected=next(x for x in cand['mc'] if x['cost']==c and x['assumedHandoffDD']==d and x['block']==block)
                assert np.isclose(m['resetBreaches']/10,expected['ddAtLeast60Pct'])
                rows.append(dict(profile=cand['profile'],scale=cand['scale'],guard=cand['guard'],cost=c,
                                 assumedHandoffDD=d,balance=result['balance'],historicalClosedDD=result['closedDD'],**m))
    assert len(rows)==72
    args.out.write_text(json.dumps(dict(status='PAIRED_CONDITIONAL_CLOSED_CASH_MC_NOT_NATIVE',walletAtHandoffUSD=seed,
                                        archiveSHA256=EXPECTED,originalReceiptSHA256=hashlib.sha256(args.frozen.read_bytes()).hexdigest(),
                                        pairedPaths=1000*len(rows),rows=rows),indent=2)+'\n')
    for cand in frozen['selected']:
      m=[r for r in rows if (r['profile'],r['scale'],r['guard'])==(cand['profile'],cand['scale'],cand['guard'])]
      worst=max(m,key=lambda r:r['inheritedBreaches'])
      delta=max(m,key=lambda r:r['addedBreaches'])
      print(cand['profile'],cand['scale'],cand['guard'],'largest rate:',worst,'largest change:',delta)
if __name__=='__main__':main()
