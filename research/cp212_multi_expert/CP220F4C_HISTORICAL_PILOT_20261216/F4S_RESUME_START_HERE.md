# CP220F4S native rolling and continuous replay

Protected research incumbent is F4E. F4S combines the standalone Growth-All profile with residual CP117 seed entries. The native adaptive selector is disabled. F4S remains rejected for promotion after the paired 2025 pilot regressed against standalone G and historical windows breached the 60% drawdown gate.

The 32-arm protocol covers starts 2012–2026 with independent USD 100 wallets and a separate continuous 2012–2026 replay, at 1:200 leverage and 1×/2× cost. Starts 2012–2021 are five-year windows. Starts 2022–2026 are partial through 2026-10-09 20:59 UTC. The same profile settings apply to every start. This is a historical native C# replay using the existing M1 tape.

- [Terminal matrix and diagnostics](F4S_MATRIX_RESULTS.json) enumerates all accepted and missing arms. The 2012 and 2013 normal rows retain the exact upstream terminal summaries and receipt hashes. Their chat-attachment raw ZIP was not available in this workspace, and those two arms were skipped.
- [Balance CSV](F4S_ROLLING_BALANCES_2012_2026.csv) contains paired costs, growth, drawdown, margin, and basket frequency where evidence is available. Candidate results are never filled from F3 or F4E.
- [Paired cost-path divergence](F4S_COST_PATH_DIVERGENCE.json) records the first differing filled orders, sizes, and prior wallet snapshots for replay pairs with both raw receipts available.
- The four 2025 pilot arms use a different input window and remain in [the prior pilot](F4S_2025_RECOVERY_TERMINAL.json). They are excluded from the 32-arm matrix.

## Reuse and resume

Use the existing build from Actions run 49795727090, artifact 16997113633, DLL SHA-256 \`ad12357c0711186e7d99e6cb9a43829dd5ea985f5f46695efeeb65705022fe34\`. The 33,859,628-byte ZIP SHA-256 is `e9510a41aaedeee0a0ac46bb721e17a5846d665be655b0fa7585f93462c73990`, verified against Actions. Verify the full artifact SHA256SUMS. The price and recovery locks are in [run_f4s_full_matrix.py](../cp220/run_f4s_full_matrix.py). Keep XAU/EUR canonical data from the original CP136 input recovery. Concatenate both checked raw BTC gzip parts and clip BTC rows at 2026-10-09 20:59 UTC. The exact checked clipped BTC hash is \`1a789e0f8f461addc40bb03adf57eb387d55492816548f28db0160786941caeb\`.

Point the runner at a directory with the three locked prices and \`f4s_matrix/\`, and at the recovered native runtime, prior profile, 2025 plan, original seed files and macro-off file. Preserve both the compressed terminal receipt and its per-batch profile/metrics files. Use the branch-pinned [upstream summary](F4S_MATRIX_PARTIAL.json) to skip the two original normal arms. Run the two costs sequentially on lower-memory hosts. If capacity supports concurrent cost groups, use separate temporary roots and one durable receipt directory. Do not interrupt a process solely to publish a checkpoint.

\`\`\`bash
python cp220/run_f4s_full_matrix.py --root "$MATRIX" --recovered "$RECOVERED" \\
  --cost 1 --continuous --upstream-summary "$UPSTREAM"
python cp220/run_f4s_full_matrix.py --root "$MATRIX" --recovered "$RECOVERED" \\
  --cost 2 --continuous --upstream-summary "$UPSTREAM"
python cp220/publish_f4s_matrix.py --root "$MATRIX" --recovered "$RECOVERED" \\
  --upstream "$UPSTREAM" --out "$REPORTS"
\`\`\`

The terminal verifier checks profile and runtime identities, cost, leverage, USD 100 starting capital, zero cash flows, cutoff, open/error status and both ledger reconciliations. Snapshot timestamps and monotonic replay clock checks are recorded from the raw receipts. A physical-prefix causality qualification for F4S, broker certification, controller-in-loop Monte Carlo, prospective DEMO, and production approval remain outstanding. Raw proprietary tape and replay logs stay private.
