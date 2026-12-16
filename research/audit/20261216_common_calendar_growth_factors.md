# F4 start stability: ending balance and common-calendar growth are separate

From the [locked 2023/2024 trace audit](https://github.com/rizanrizan93/Forex-scanner/blob/5479637787900ad63382be5880c9827c947f71b4/research/cp212_multi_expert/CP220F4C_HISTORICAL_PILOT_20261216/ADJACENT_START_AUDIT_2023_2024.json), measure both wallets only on Jan 2024 to Oct 2026, using the prior wallet at the common start as the denominator. These are **existing native historical paths**. No ledger recombination, synthetic sizing, time routing or early balance reset. The 2023 carried basis is the archived prior balance (prior equity agrees), not a fabricated new cash transfer. The 2024 launch begins at $100.

| Variant and cost | 2023 carried growth over shared interval | Fresh 2024 growth over shared interval | Fresh / carried growth | Fresh / carried ending dollars |
|---|---:|---:|---:|---:|
| F4A+B 1× | 165.85× | 289.41× | 1.75× | 0.94× |
| F4A+B 2× | 97.10× | 241.30× | 2.49× | 1.35× |
| F4E 1× | 36.27× | 324.44× | 8.94× | 4.81× |
| F4E 2× | 162.83× | 273.18× | 1.68× | 0.91× |

Individual identity checked to 1e-12 in all four pairs: `fresh_end / carry_end = fresh_open / carry_open * (fresh_end / fresh_open) / (carry_end / carry_open)`. Full values:

```json
[
  {
    "variant": "AB_EXPANDED",
    "cost": 1,
    "carry_wallet": 185.8742237454712,
    "fresh_wallet": 100,
    "carry_growth": 165.84866400064172,
    "fresh_growth": 289.41137609247306,
    "fresh_to_carry_overlap_growth": 1.7450329059711525,
    "terminal_ratio": 0.9388245829936761
  },
  {
    "variant": "AB_EXPANDED",
    "cost": 2,
    "carry_wallet": 184.71258951674474,
    "fresh_wallet": 100,
    "carry_growth": 97.09869909642534,
    "fresh_growth": 241.29624840892717,
    "fresh_to_carry_overlap_growth": 2.485061598706943,
    "terminal_ratio": 1.3453666613675321
  },
  {
    "variant": "CROSS_WALLET_EXPANDED",
    "cost": 1,
    "carry_wallet": 185.8742237454712,
    "fresh_wallet": 100,
    "carry_growth": 36.27453200864122,
    "fresh_growth": 324.44264229523174,
    "fresh_to_carry_overlap_growth": 8.944088988327785,
    "terminal_ratio": 4.811903882151765
  },
  {
    "variant": "CROSS_WALLET_EXPANDED",
    "cost": 2,
    "carry_wallet": 184.71258951674474,
    "fresh_wallet": 100,
    "carry_growth": 162.82507112320326,
    "fresh_growth": 273.17769428364727,
    "fresh_to_carry_overlap_growth": 1.6777372943810636,
    "terminal_ratio": 0.9082961257651426
  }
]
```

F4A+B narrows the dollar-ending gap, but both fresh paths still grow faster on the same calendar segment. The similar dollar endpoints are partly explained by the extra cushion carried from 2023. F4E stress has the same qualitative effect despite a different ranking by ending dollars. This does not prove cold mode is superior: carried wallet, mode and native history all differ. Both starts are partial, not five-year qualifications. Avoid optimizing to make adjacent dollar endings artificially equal. Keep exact per-cost funding, and report matched-age and common-calendar growth separately. For cause, inspect first fulfilled/dropped opportunity at overlap and test only one state/feasibility change with both costs against F4A+B and protected F4E.

F4U 2023 is terminal and rejected versus A+B; 2024 candidate remains unconfirmed at this source. No new native replay or LIVE change.
