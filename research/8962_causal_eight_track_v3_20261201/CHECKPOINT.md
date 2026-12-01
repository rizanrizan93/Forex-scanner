# RIZAN 8962 Causal Eight-Track V3 — checkpoint

Research-only JavaScript reference kernels, no LIVE authority. Eight modular source files, one integrated fixture. To reproduce with Node.js: `node research/8962_causal_eight_track_v3_20261201/09_integrated_fixture.mjs`. The same source functions and tests were actually executed in a V8 isolate in this session (module import syntax itself was not exercised). Unit tests and integration trace prefix checks passed. First fixture was rejected for zero admissions; subsequent fixture uses explicitly mocked recovery certification, not independent evidence. The synthetic mean balances and daily-mark drawdowns must never be represented as market profits, floating DD, or validation of the $2.889B incumbent. The historical frozen benchmark has not changed. No native replay was executed in this session.

```json
{
  "checkpoint": "RIZAN_8962_CAUSAL_EIGHT_TRACK_V3_20261201",
  "status": "REFERENCE_KERNELS_TESTED_SYNTHETIC_ONLY_NO_PROMOTION",
  "parent": "812f54b9595eb26fd3e633397fdf079b41f9a0dd",
  "frozen_B1": {
    "commit": "2ece9d37c86440d408883c2288c6c4b5511dbea1",
    "balance": 2889121804.3127027,
    "dd_pct": 51.939758844627946
  },
  "frozen_B2": {
    "balance": 2441364966.2162995,
    "dd_pct": 58.893400931121555
  },
  "cutoff": "2026-11-13T03:00:00Z",
  "steps": [
    [
      "regime_discovery",
      "751cdb246d5882656a463e1a1b872154c3504c82"
    ],
    [
      "continuous_shadow_learning",
      "be8e154e0229deaf16e5c96f93edfe347b1ad17d"
    ],
    [
      "strategy_selection",
      "be9ebfa75998801ed9bb5ddf9bccf2be8ec84dfc"
    ],
    [
      "configuration_selection",
      "300d541e6b18d26ebe25f71360beb2810686d16c"
    ],
    [
      "edge_decay",
      "9c5fb66f42cb9e7608e43852b43b67aef74f5d96"
    ],
    [
      "capital_allocation",
      "a78822e9c067d11a42d949ab663c5f5287cfcf74"
    ],
    [
      "crisis_recovery",
      "40228cf845e4c4f9124d49c89bc8bfd47e0f0ea6"
    ],
    [
      "self_optimization",
      "cfffda09cec3914167a362d0d982b56c41c3a146"
    ]
  ],
  "regressions": [
    [
      "same_timestamp_shadow_eviction",
      "c30e7216b2a0fd19b17353a1c9aab759a059ba90"
    ],
    [
      "flat_equity_recovery_deadlock",
      "4a4f78e51fdd1cb12130536bf43f296869394efa"
    ],
    [
      "unavailable_incumbent_switch",
      "b8579ae7a5d5f883e005e16797ae36beccd5ae37"
    ],
    [
      "fixed_evaluation_horizon",
      "7278fa06a4fbd379410d5344342c167d80ebb1ae"
    ]
  ],
  "integration": {
    "first_commit": "146f9e7e234540ab917c8a3510e08c2199d00c27",
    "first_100_paths_zero_trade": 100,
    "first_result_rejected": true,
    "second_commit": "ff355c92157b101d2761bb1fc3daf839e8e45e8f",
    "verified_source_commit": "9796d446f386aa52f4b297f54c24ff24c15ff075",
    "unit_modules_passed": 8,
    "prefix_checks": 5,
    "synthetic_paths": 100,
    "days_per_path": 360,
    "mean_end": 224.48833254456923,
    "mean_fixed_end": 66.42179052778357,
    "mean_trades": 271.25,
    "daily_mark_dd_p95": 0.031254294188786225,
    "fixed_daily_mark_dd_p95": 0.5469068263162578,
    "zero_trade_paths": 0,
    "review_eligible": 0,
    "notes": "Designed synthetic regime sequence with artificial arm means, fixed-a weak control and mock recovery certification. Same seeds reused after repair; not independent OOS, not broker replay or historical Monte Carlo."
  },
  "new_native_replays": 0,
  "new_historical_monte_carlo_paths": 0,
  "production_changes": false,
  "blockers": [
    "Private exact market archives and previous full checkpoint ZIP not mounted; Library and Drive searches did not locate required files.",
    "No .NET/C# compiler/runtime found in current container; existing native build artifacts require matching inputs.",
    "No complete closed-candle feature generator, durable state restore, true multicurrency/basket shadows, fill/lot sizing, stop-out, broker capacity or real tick integration.",
    "Heuristic scores not calibrated under serial correlation or multiple testing; recovery recertification simulated only.",
    "Historical Phase A admissions remain retrospective in parent; full autonomous selection and independent OOS not certified."
  ],
  "next_gate": [
    "Recover and verify exact parent archive/price SHA256 inputs per 4fe13f4dad4864a987311c42d529c9dbfab23e35.",
    "Port research kernels into isolated C# native challenger; implement durable state, exact event-time and flat-boundary contracts.",
    "Run matched native control and challenger B1/B2/A1/A2 through available 2026 cutoff and physically truncated feeds, then independent holdout; extend data to Nov 30 if verified.",
    "Evaluate historical and stress floating DD, block-bootstrap MC and true market-path scenarios, cap10, margin, fees, broker lot/notional/stop-out, 15 baskets/month, $10B research objective. No live promotion without all gates."
  ]
}
```
