# A7 evidence boundary: join historical wallet parity to native EUR growth

Independent join of [the 18-wallet report](https://github.com/rizanrizan93/Forex-scanner/blob/65712e06490cb2a5ffc629255f85204efbec59b7/research/f3m_a7b/A7B_HISTORICAL_WALLET_PARITY.json) with [the six separate native EUR-growth controls](https://github.com/rizanrizan93/Forex-scanner/blob/65712e06490cb2a5ffc629255f85204efbec59b7/research/f3m_a7_eur/A7_EUR_FINANCIAL_PARITY.json) at the latest published A7 checkpoint. Matched M5/M mode, capital and fee, same start and cutoff. All six endings and compressed receipt SHA-256 values agree across the two reports. This is a comparison of archived hashes, not new execution.

| Capital | Fee | Ending | Matched receipt prefix |
|---:|---:|---:|---|
| $100 | 1x | $76.37 | 4938b70f41f6 |
| $100 | 2x | $65.29 | c27bc28586e5 |
| $500 | 1x | $344.12 | d0301baa4c7b |
| $500 | 2x | $315.61 | 632d7496c40c |
| $2500 | 1x | $16223.24 | a3f6676b8037 |
| $2500 | 2x | $9025.59 | 31184ea68e2f |

**Key limitation verified in actual source.** [The EUR patch](https://github.com/rizanrizan93/Forex-scanner/blob/65712e06490cb2a5ffc629255f85204efbec59b7/research/f3m_a7_eur/apply_a7_eur.py) disables the EUR tape and feeds generated signals in the single-wallet `Run` path, but explicitly adds a native-EUR rejection to the interleaved wallet qualification entry point. The [wallet runner](https://github.com/rizanrizan93/Forex-scanner/blob/65712e06490cb2a5ffc629255f85204efbec59b7/research/f3m_a7b/F3mHistoricalWallets.cs) batch-builds the common growth tapes and calls `AdvanceMarket(Next)` without an explicit generated EUR signal. Removing the guard alone is therefore not a valid joint test: a missing signal may look like ordinary no-entry rather than failed wiring, and the old batch data path is still present.

Proposed minimal proof: connect native EUR at the same open/close phase of the interleaved runner; require the six exact receipts above under the same prices/cutoff, plus positive per-arm generated/consumed telemetry where EUR is enabled. Forbid or instrument protected tape access, including computed caches, so different single-arm and interleaved execution paths cannot pass silently. Then combine EUR, seed, XAU and BTC producer switches, enforce the mode matrix and rerun all 18 arms before calling the combined route tape-free. This checkpoint does not verify the later private Work result, a full Medium unified replay, broker or LIVE readiness.
