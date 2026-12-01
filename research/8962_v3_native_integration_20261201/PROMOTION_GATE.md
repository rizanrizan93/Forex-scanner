# V3 adaptive cBot promotion gate — research only

Status: **BLOCKED / shadow audit only**. The incumbent freeze at 2ece9d37c86440d408883c2288c6c4b5511dbea1 remains immutable. The 44-module baseline and native entry/exit/order sizing are not replaced. No LIVE/VPS/main deployment.

| Gate | Required evidence |
|---|---|
| Reproducibility | Exact input, profile and runtime hashes; full 2012–2026 terminal ledger reconciliation; fresh B1 parity and full paired B2 replay. Actual cutoff 2026-11-13T03:00Z unless new provenance-verified input is supplied. |
| Causality | Physical historical truncation of actual raw feeds; equal decisions before truncation; closed bars and outcomes strictly before decision; no retrospectively selected phase-A admissions in any prospective candidate. |
| Growth | Continuous shared $100 wallet, no resets/deposits; B1 >= $2.8B retention floor, $10B research objective; full A1/A2/B1/B2 challenger and trade/fee reconciliation. Do not select a model by final balance alone. |
| Risk | Actual floating DD <60%, stress results reported separately, including probability of 60% breach and stopping frequency; sampled marks are not floating DD. |
| Capacity | At most 10 simultaneous broker positions under existing requirement, leverage 1:200, margin <=50%, real broker max volume, lot increments, stopout, slippage, market impact and liquidity. The archived $2.889B run used 2,069 simultaneous positions, so it does not pass this gate. |
| Generalization | Independent unseen holdout/forward demo, nested time-ordered selection and calibration, no claims about actual 2027–2037 returns. |
| cBot | Integrate all eight causal kernels as a versioned decision authority only after the preceding gates; verify order ownership, shared wallet, persistent idempotence, broker ACK, reconnection, stale-data fail-safe, weekend policy, replay/native/demo reconciliation, rollback. |

All gates require actual receipts. Synthetic fixtures, normalized-R shadow screens and stress proxies do not satisfy full native or broker gates. Never report a target as achieved without a completed receipt. A failed gate preserves the prior freeze and records the rejected challenger. Final .algo release requires separate explicit approval after certification.
