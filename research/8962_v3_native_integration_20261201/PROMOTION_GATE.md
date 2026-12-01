# V4 adaptive cBot promotion gate (branch-specific override) — research only

Status: **BLOCKED / shadow audit only**. The incumbent freeze at 2ece9d37c86440d408883c2288c6c4b5511dbea1 remains immutable. The 44-module baseline and native entry/exit/order sizing are not replaced. No LIVE/VPS/main deployment.

| Gate | Required evidence |
|---|---|
| Reproducibility | Exact input, profile and runtime hashes; full 2012–2026 terminal ledger reconciliation; fresh B1 parity and full paired B2 replay. Actual cutoff 2026-11-13T03:00Z unless new provenance-verified input is supplied. |
| Causality | Physical historical truncation of actual raw feeds; equal decisions before truncation; closed bars and outcomes strictly before decision; no retrospectively selected phase-A admissions in any prospective candidate. |
| Growth | Continuous shared $100 wallet, no resets/deposits; B1 >= $2.8B retention floor, $10B research objective; full A1/A2/B1/B2 challenger and trade/fee reconciliation. Do not select a model by final balance alone. |
| Risk | Actual floating DD <60%, stress results reported separately, including probability of 60% breach and stopping frequency; sampled marks are not floating DD. |
| Capacity | No artificial ten-position ceiling. Research default is uncapped by position count. Actual account limits must be verified: maximum simultaneous positions (if specified), per-order/aggregate symbol volume and step, rolling activity limits, dynamic leverage tiers, estimated incremental margin, free margin, portfolio risk, existing and pending reservations, costs, liquidity, stop-out, slippage and market impact. Research leverage 1:200; actual broker leverage may differ. Internal margin <=50% equity. Unknown/stale account contract blocks new live admission. Archived 2,069 positions are neither proof of a violation nor of actual broker capacity. |
| Generalization | Independent unseen holdout/forward demo, nested time-ordered selection and calibration, no claims about actual 2027–2037 returns. |
| cBot | Integrate all eight causal kernels as a versioned decision authority only after the preceding gates; verify order ownership, shared wallet, persistent idempotence, broker ACK, reconnection, stale-data fail-safe, weekend policy, replay/native/demo reconciliation, rollback. |

All gates require actual receipts. Synthetic fixtures, normalized-R shadow screens and stress proxies do not satisfy full native or broker gates. Never report a target as achieved without a completed receipt. A failed gate preserves the prior freeze and records the rejected challenger. Read-only CapacityInspector is not the adaptive trading cBot; it does not grant order authority. Final trading .algo requires completed certification; deployment remains prohibited until separately authorized.
