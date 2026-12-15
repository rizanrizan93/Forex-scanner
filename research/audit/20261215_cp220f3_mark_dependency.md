# CP220F3: ineligible donor mark dependency

## Finding
The F3 patch applies BTC readiness *after* the selector scores donors. The scorer intersects strictly prior marks across I, X and M before it filters wallet-compatible rows. Consequently, if M marks are missing, sparse or stale while M is ineligible, I and X can have sufficient fresh comparable evidence but F3 still cannot evaluate their head-to-head comparison. This is a source-level dependency, not a demonstrated historical outage, data leak, or explanation for any realized P&L.

Pinned source: 7441c55cd495ce1773f027d0bddbb0ace61032f4, `research/cp212_multi_expert/cp220/Cp220GrowthSelector.cs` and patches `apply_cp220f2.py` / `apply_cp220f3.py`. F3's intent to preserve active M during an outage is unchanged by this finding; this diagnostic only compares I and X when I is incumbent and M is not ready.

## Diagnostic
Python mirror of the relevant score and readiness order. No C# binary executed and no new historical replay. Varied the mark series of the ineligible donor only, holding I/X, clock, thresholds and wallet fixed. First column is F3 dependency order, second is the diagnostic ineligible-M exclusion. Both enforce two consecutive synthetic daily evaluations and strictly prior common dates. Result:

```json
{
  "complete": [
    "X",
    "X"
  ],
  "missing_m": [
    "I",
    "X"
  ],
  "stale_m": [
    "I",
    "X"
  ],
  "sparse_m": [
    "I",
    "X"
  ],
  "ready_common_control": [
    "M",
    "M"
  ],
  "same_clock_future_marks_ignored": true
}
```

## Next comparison
Use identical native inputs, receipts and flags for baseline F3 and a challenger changing only the comparison universe when I is incumbent and M is not ready. Preserve the original intersection when all modes are eligible. Require I/X common marks, same bounds/anchors/thresholds, and log first divergent decision and evidence. If no historical decision diverges, report an outage-resilience finding only. A separate opportunity-cost ablation should force I on the same paired 2013 book and track skipped seed intents, compounding and matched settlement. Do not claim the mark dependency caused the 2013 result: F3 actually switched 6/10 times, and ended 61.00%/99.09% below standalone I at 1×/2× costs. Mixed mode has a path-dependent wallet; X basket P&L alone does not identify the effect of switching.

M5 restored financial benchmark is durably tracked in 3e4e9f87dd66f2f23a588e10a6120c7777cf5839, not the original CP175 binary. Original Actions artifacts 16600918784 and 16608178301 still show non-expired with original published digests (checked 2026-12-15); do not mislabel rebuilt parity as original archive preservation.

## Reproduce fixture
```python
#!/usr/bin/env python3
"""Synthetic selector dependency diagnostic; no market data, replay, or live code."""
import math, json

def score(book, now, wallet, modes):
    maps = {mode: {d: x for d, x in book[mode].items() if now-100 <= d < now} for mode in modes}
    common = sorted(set.intersection(*(set(x) for x in maps.values())))
    if len(common) < 11 or common[-1] < now-4:
        return {}
    e = len(common)-1
    def anchor(days, count, tolerance):
        b = next((i for i in range(e, -1, -1) if common[i] <= common[e]-days), -1)
        return b if b >= 0 and common[b] >= common[e]-days-tolerance and e-b >= count else -1
    f = anchor(14, 10, 4)
    if f < 0:
        return {}
    h = [(f,.50),(anchor(28,20,7),.30),(anchor(84,60,9),.20)]
    h = [(i,w) for i,w in h if i >= 0]
    result = {}
    for m in modes:
        a = maps[m]
        first, last = a[common[f]], a[common[e]]
        if any(x < wallet*.25 or x > wallet*4 for x in first):
            continue
        values = tuple(sum(w*28/(common[e]-common[i])*math.log(last[k]/a[common[i]][k]) for i,w in h)/sum(w for i,w in h) for k in range(2))
        recent = tuple(math.log(last[k]/first[k]) for k in range(2))
        start = min(i for i,_ in h)
        dd = max(1-a[common[i]][k]/max(a[common[j]][k] for j in range(start,i+1)) for k in range(2) for i in range(start,e+1))
        result[m] = (values,recent,dd,common[e])
    return result

def best(current, s):
    if current not in s:
        return current
    choices = [m for m,(v,r,dd,_) in s.items() if m != current and dd < .60 and min(v)>0 and min(r)>0 and all(a>b+.025 for a,b in zip(v,s[current][0]))]
    return min(choices,key=lambda m: (-min(s[m][0]),m)) if choices else current

def admission(book, day, ready, arm):
    # F3 scores everyone before applying readiness. Diagnostic changes only
    # the required comparison universe for I->X while M is not eligible.
    modes=("I","X") if arm=="available_pair" and not ready else ("I","X","M")
    result=score(book,day,100,modes)
    if not ready:
        result.pop("M",None)
    return result

def two_evaluations(book, ready, arm):
    first, second = (best("I",admission(book,day,ready,arm)) for day in (100,101))
    return first if first==second else "I"

def main():
    clean={"I":{d:(100.,100.) for d in range(1,101)},
           "X":{d:(100*math.exp(.008*d),100*math.exp(.006*d)) for d in range(1,101)},
           "M":{d:(100*math.exp(.010*d),100*math.exp(.009*d)) for d in range(1,101)}}
    missing=dict(clean,M={})
    stale=dict(clean,M={d:x for d,x in clean["M"].items() if d<=92})
    sparse=dict(clean,M={d:x for d,x in clean["M"].items() if d>=95})
    future=dict(clean,X={**clean["X"],100:(1e99,1e99),101:(1e99,1e99)})
    tests={}
    for tag,book in [("complete",clean),("missing_m",missing),("stale_m",stale),("sparse_m",sparse)]:
        order=[two_evaluations(book,False,arm) for arm in ("f3","available_pair")]
        assert order==(["X","X"] if tag=="complete" else ["I","X"]), (tag,order)
        tests[tag]=order
    tests["ready_common_control"]=[two_evaluations(clean,True,arm) for arm in ("f3","available_pair")]
    assert tests["ready_common_control"]==["M","M"]
    for arm in ("f3","available_pair"):
        assert admission(future,100,False,arm)==admission(clean,100,False,arm)
    tests["same_clock_future_marks_ignored"]=True
    print(json.dumps(tests,indent=2))
if __name__=="__main__":
    main()
```
