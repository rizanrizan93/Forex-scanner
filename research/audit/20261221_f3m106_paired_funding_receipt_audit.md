# F3M106 funding receipt audit (2026-12-21 WIB)
Source: `6b8e0fc17e03a7fc2c9965e68e60466afe403a82`, F3M106_ROLLING_FUNDING_REPORT.json, F3M106_MC_BLOCK_DIAGNOSTIC.json and F3M106_OFFLINE_ROLLING_HARNESS.patch. Independently recomputed from published aggregate receipts, not a new market replay.

20 canonical completed arms, 10 paired comparisons. Excluded the provisional timezone pilot and failed/unfinished arms. Each $50 arm received exactly $50 one calendar month later; the control starts at $100. All published Boolean reconciliation gates pass for included arms. Positive differences favor deposit for ending balance; positive DD difference is worse.
 
| Start | Fee factor | Ending balance difference ($) | Cashflow-adjusted DD difference (percentage points) | Closed-order difference |
|---|---:|---:|---:|---:|
| 2012 | 1 | 10641.92 | 0.03622 | 0 |
| 2012 | 2 | -3407.62 | -0.00056 | -2 |
| 2013 | 1 | 0.01 | -0.00001 | -16 |
| 2013 | 2 | 1503.80 | 1.54458 | 587 |
| 2014 | 1 | 26.17 | 0.33542 | -6 |
| 2014 | 2 | 613.85 | 0.82511 | -5 |
| 2025 | 1 | -2.14 | 1.80280 | -6 |
| 2025 | 2 | 3.77 | 0.89507 | 1 |
| 2026 | 1 | -4.45 | 0.49359 | -1 |
| 2026 | 2 | -8.86 | 0.47916 | -3 |

The two most recent partial starts do not show a universal advantage; 2026 $50 had a lower closing balance and higher drawdown under both fees. 2025 closed below $100 total contributions in all four arms. Weekly-block hourly-equity diagnostic 2025 P95: $50 path 65.94%/69.66%, $100 path 67.34%/71.04% at normal/stress fees. Diagnostic only, not controller-in-loop P95. Near-tie 2013 normal balance is economically immaterial. Historic three complete windows here are not the full grid.

The research harness injects scheduled contributions directly through PilotApplyDeposit, not through the live receipt/observation path in FundingLifecycle.Observe. Replay success therefore cannot close the same-timestamp cashflow/DD finding. Commission/slippage stress is not a spread/tick/broker stress; broker liquidation is not simulated. No claim of live qualification.