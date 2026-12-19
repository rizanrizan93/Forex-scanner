# F3 Medium broker-quote wallet lifecycle

The A9 replay patch separates the native wallet minute open, position management at a quote, and minute finalization. Historical replay retains its original price path, ACK delays, order simulation and accounting. A broker-shadow caller supplies timestamped bid/ask and explicit observed growth signals and seed points. Synthetic quote advancement during a fill is disabled for that caller. XAU growth admission additionally requires an observed external snapshot.

The shadow coordinator requires all 18 mode/capital/cost addresses in distinct native scopes and one separate virtual Medium wallet. It certifies the evidence book immediately before the logical decision minute. Same-boundary events remain queued. Any partial frame failure stops the coordinator. The caller must still synchronize the symbol feeds and provide warm indicators, protected donor configurations, and the qualifying market inputs.

Run `NovemberReplay --f3m-broker-wallet-selftest` for the tick-driven fixture. The fixtures used CP117 geometry at $100, $500 and $2,500, with three market paths and cost factors 1× and 2×. All 18 fixtures opened and closed virtual positions and matched when interleaved. The separate coordinator fixture left all 18 same-boundary close marks unpublished until the next eligible decision.

Compare the native historical ledger with `python research/f3m_a9/native_wallet/qualify_replay_fixture.py REFERENCE CANDIDATE`. The reference built from research commit `40f42816710b282d0f18b67c95de45f41cc29f0d` matched the candidate byte for byte on the uncompressed historical export for both costs. Each synthetic export contains 60 orders and 60 baskets. SHA-256 at 1× is `7c9e40933c63f948e912daa8669d7b9d31a31a5bac8e770d05fabbac03d84f52`; at 2× it is `aa1a1ca1ca706a40a2a4ac01965c97f5f5ed6d97da4816f9cb2c3086532a4f03`.

The fixture does not establish full donor interleaving on actual ticks. The cTrader feed transport into the wallet runtime, all-donor warm-up and restart, XAU realtime admission, and the real broker wallet remain unqualified. The broker quote wallet never routes orders to cTrader.
