# Cloud reachability and market freshness are separate

Read `CLOUD_PORT_STATUS.json` at `45868d4006b678047ea449bfcf059b84eb7b30d2`: the real Cloud connectivity observation is TLS/health only, zero broker orders, no restart verification. The standalone continuity fixture at `108fa747eb4f427794363c727d5948b389642c0c` covers calendar-gap counting and restarted deduplication, not a session-aware closure.

Executed a proposed **synthetic, no-order contract**, not against production code, cTrader or the VPS. Treat the freshness threshold below as a test-only value.

| Transport | Per-symbol session | Quote | Expected |
|---|---|---|---|
| Up | Open | Fresh | OBSERVING |
| Up | Closed | Stale | SESSION_CLOSED |
| Up | Closed after restart | None | SESSION_CLOSED |
| Up | Reopened | None | WAIT_FRESH_QUOTE |
| Up | Reopened | Fresh | OBSERVING |
| Down | Closed | None | LINK_DOWN |

Also exercised a persisted last-processed bar ID of 59: on reopening, callback IDs 59, 60, 61 produced only 60 and 61. Separate logical bar-end time from observed time: when ID 60 arrives after reopening it must not retroactively become known during closure. A retrospective catch-up may warm indicators; it is not evidence that decisions could be made then. Apply the schedule independently for each symbol, using the exact broker account's reported sessions, not a fixed XAU calendar copied onto EUR/BTC. No production deployment or change.