# F4P shared-cap telemetry: reconcile counts, not opportunities

From the pinned [F4P terminal](https://github.com/rizanrizan93/Forex-scanner/blob/c32e65080c783c5da8c115817be44c00bb6cfb62/research/cp212_multi_expert/CP220F4C_HISTORICAL_PILOT_20261216/F4P_OPPORTUNITY_TERMINAL.json), inclusion-exclusion yields:

```json
[
  {
    "cost": 1,
    "rows": [
      {
        "symbol": "XAUUSD",
        "total": 175,
        "both": 154,
        "risk_only": 15,
        "margin_only": 6,
        "neither": 0
      },
      {
        "symbol": "EURUSD",
        "total": 37,
        "both": 4,
        "risk_only": 2,
        "margin_only": 31,
        "neither": 0
      },
      {
        "symbol": "BTCUSD",
        "total": 17,
        "both": 1,
        "risk_only": 16,
        "margin_only": 0,
        "neither": 0
      }
    ],
    "total": 229,
    "margin_only": 37
  },
  {
    "cost": 2,
    "rows": [
      {
        "symbol": "XAUUSD",
        "total": 159,
        "both": 149,
        "risk_only": 7,
        "margin_only": 3,
        "neither": 0
      },
      {
        "symbol": "EURUSD",
        "total": 37,
        "both": 6,
        "risk_only": 1,
        "margin_only": 30,
        "neither": 0
      },
      {
        "symbol": "BTCUSD",
        "total": 18,
        "both": 0,
        "risk_only": 18,
        "margin_only": 0,
        "neither": 0
      }
    ],
    "total": 214,
    "margin_only": 33
  }
]
```

At the logged shared-zero attempts on the original path, just 37/229 and 33/214 were margin-but-not-risk, mostly EUR. Removing the margin check alone cannot make the other fixed-snapshot attempts pass their simultaneously logged risk constraint. This is **not** a bound on fills or P&L after a policy changes the path, nor assurance even the margin-only attempts would pass the remaining checks. F4R actually tested a margin change and regressed at both costs. Do not expand or retune that arm.

The [F4P patch](https://github.com/rizanrizan93/Forex-scanner/blob/c32e65080c783c5da8c115817be44c00bb6cfb62/research/cp212_multi_expert/cp220/apply_cp220f4p_opportunity_audit.py) records counters after admission gates and sample rows without a stable intent ID, with a 12,000-row detail cap. The same rows can mean a retry or two independent candidate intents. Matching on instrument and timestamp alone is not sufficient; even full shared-cap samples do not cover upstream intent admission. Synthetic fixture:

```javascript
const row={Symbol:"XAUUSD",Kind:"SHARED_ZERO",At:"2025-06-05T12:01:00Z",Balance:100,Requested:1,Granted:0,Risk:8,RiskBudget:3,Margin:20,MarginBudget:7};
const trace=(ids)=>ids.map((id,i)=>({...row,decision_id:id,attempt:i+1}));
const legacy=(rows)=>rows.map(({decision_id,attempt,...f4p})=>f4p);
const retry=trace(["A","A"]),competing=trace(["A","B"]);
const unique=rows=>new Set(rows.map(x=>x.decision_id)).size;
if(JSON.stringify(legacy(retry))!==JSON.stringify(legacy(competing))||unique(retry)!==1||unique(competing)!==2)throw Error("fixture");
console.log("PASS: identical F4P admission events can denote one retried decision or two distinct opportunities.");
```

Next audit should start at native signal availability. Record a stable per-run intent key (donor, symbol, origin, side, signal UTC and native ID), and separate attempt sequence/stage and eventual execution ID. Store pre-gate outcomes, requested/minimum/granted size in native units and first reason plus overlap mask; distinguish unknown/unreached from false. Correlate cost arms by exact intent key while reporting opportunities present in one arm only. Report unique intents and attempt counts separately; reconcile terminal, retried and unclassified groups. None of this fixture is broker parity or evidence of incremental profit. No new market replay, strategy change or LIVE action.
