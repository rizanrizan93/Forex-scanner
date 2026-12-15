# Frozen baseline control and aligned start diagnostic

The start-2023 F4C control reproduced the frozen F3 runtime exactly across the order, basket, cash and equity ledgers, the monthly and annual rows, and ending balance at both 1× and 2× costs. Both controls used the original F3 2023 book. The start-2024 control, with a new book formed using the same original builder and shared physical price prefix, reproduced the archived 2024 ending balances exactly. The two windows use the same 2020-origin prices, cutoff, flag values and portfolio configuration. Each has the common shadow observations of its own fresh start.

| Start | Normal USD | Stress USD | Total switches normal / stress |
|---|---:|---:|---:|
| 2023 | 509.4677691002404 | 259.0889991937653 | 3 / 3 |
| 2024 | 19543.862713041 | 15101.123438760125 | 13 / 13 |

At the first aligned date in January 2024, the start-2023 wallet had 185.8742237454712 USD and mode M on normal cost. The fresh 2024 wallet had 100 USD and mode I. On January 2, the 2023 path first entered BTCUSD at 04:00:02 UTC and lost 23.66309185881654 USD. The 2024 path first entered EURUSD at 17:00:02 UTC and lost 1.084000000000358 USD. Stress gives the same first-entry contrast. This establishes that the endpoint inversion persists after matching the price inputs and builder policy and manifests as a state and order divergence in the aligned period. It does not assign the full terminal gap to that first BTC basket.

The two 2023 cost paths first diverged in execution cost and exit time on the January 4 EURUSD trade with the same intent and size. The first size mismatch occurred before the first strategy switch, at 07:30:02 UTC on January 6, when the same EURUSD intent used 3,000 units at 1× and 2,000 at 2×. The paths diverged in intent after 23 matched order identities. The early March 10 EURUSD intent appears in normal and is absent from the corresponding stress path, while both are still in M.

The benchmark control trace is in [F3_CONTROL_ANOMALY_TRACE.json](F3_CONTROL_ANOMALY_TRACE.json). An opt-in cross-wallet candidate is prepared for missing base evidence. Its paired comparison uses two native shadow histories at comparable pre-window wallet sizes and identical scoring dates. It preserves the existing positive-edge, BTC readiness, paired-cost, drawdown and confirmation rules. Compilation and self-tests are separate from the historical financial comparison.
