# F4U: agreement between donors is not closeness to the actual wallet

Read the [pinned switch and resume evidence](https://github.com/rizanrizan93/Forex-scanner/blob/5479637787900ad63382be5880c9827c947f71b4/research/cp212_multi_expert/CP220F4C_HISTORICAL_PILOT_20261216/F4U_2023_RESUME_CHECKPOINT.md), adjacent-start JSON and F4U patch. F4U's additional test is a 2× maximum difference *between* prior anchor balances at each fee level; it does not narrow the actual-wallet band [0.25×, 4×], or require that the two portfolios operate on different sides of the actual wallet. The usual closest-scale ranking is then applied only to surviving pairs.

At the logged Aug 15, 2024 normal-path X→I comparison, use the F4E $678.54 actual wallet as a common **diagnostic origin**. The archived exact F4E anchors and the reported rounded replacement X anchors yield:

```json
{
  "wallet": 678.5442188307851,
  "f4e": {
    "relative": [
      2.833321028644336,
      2.8059754129743735
    ],
    "max_relative_wallet": 1.8579376480016923,
    "sum_abs_log_wallet": 2.0732007513249853
  },
  "f4u_rounded_anchor": {
    "relative": [
      1.0406975814929078,
      1.1037895348839744
    ],
    "max_relative_wallet": 1.9335512168399827,
    "sum_abs_log_wallet": 2.3762687032745937
  }
}
```

The ratio between donor anchors becomes much closer to 1.0, but every reported replacement anchor is above the common actual-wallet origin, and overall log-distance to it increases. F4E had one donor on each side. Values for F4U are approximate because its guide rounds the X anchors. This is not an assumption that F4U used the same actual wallet, and does not attribute the terminal regression to this switch. The gate permits donor pairs both near 4× a wallet: equal scales but potentially different minimum-lot feasibility from it.

Keep the failed 2023 F4U result; do not rerun to make it pass. Log both metrics plus the signed difference from the actual wallet, paired minimum-lot feasibility and common dates if the saved 2024 run resumes. Favor auditing native available size over a third scale threshold. Before testing any replacement, prove disabled traces and holdout P&L. No newly simulated returns, strategy changes, or LIVE action.
