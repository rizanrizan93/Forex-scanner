# CP220F4C historical pilot

The previous research checkpoint is `3419a49a40d993e68b90ca21f66e4ff87be6726c`. This checkpoint records actual native donor parity and private input recovery. It does not certify an increase in adaptive financial performance. The frozen F3 full rolling matrix and continuous reconciliation remain available in [CP220F3_FINAL_20261215](../CP220F3_FINAL_20261215).

## Verified before cohort expansion

- The corrected XAU, EUR and BTC price prefixes, market daily, EUR seed and XAU seed all match the six existing historical input locks. The 2023 and 2024 experiment uses the same 2020-origin physical prefix and the existing cutoff of October 9, 2026 at 20:59 UTC.
- F4C reproduced the six exact start-2023, $100 standalone checkpoints for I, X and M under both 1× and 2× cost. Receipt hashes, profile hashes and results are in [EXACT_RECOVERY_GATE.json](EXACT_RECOVERY_GATE.json).
- Those six receipts reproduce the actual F3 2023 original book SHA-256 `33be9c3269744468e12d6e73ae285f5b5a740246c97144c368e2ae14732e0787` and 1,269 common daily marks.
- The private replacement handoff ZIP is `RIZAN_CP220F4C_EXACT_PILOT_INPUTS_20261216.zip`. It contains the pilot inputs, profiles, six protected receipts, the exact original book and the seed recipe references. The former 208,432,845-byte continuation ZIP did not materialize in this workspace. No raw price data, seed binary, shadow books, full native receipts or credentials are in this commit.

## Resume the historical experiment

All 36 predeclared native reference arms are accepted. The two X reference arms for 2024 / $2,500 were interrupted by a host SIGKILL during concurrency and accepted after individual retry. The other 34 receipts were reused unchanged. See [NATIVE_COHORTS.csv](NATIVE_COHORTS.csv) and [NATIVE_COHORT_AND_BOOK_EVIDENCE.json](NATIVE_COHORT_AND_BOOK_EVIDENCE.json).

The 2023 and 2024 F4C controls reproduce the corresponding archived F3 balances to full precision. For each controlled input and book, both costs match the frozen F3 runtime across order, basket, cash and equity ledgers, monthly rows, annual rows, and ending balance. See [CONTROL_FINDINGS.md](CONTROL_FINDINGS.md).

The private archive `RIZAN_CP220F4C_NATIVE_COHORT_RECEIPTS_20261216.zip` has the full 36-arm manifest. Extract it alongside the two private input ZIP parts under one root. Existing accepted receipts resume by SHA-256. The input and cohort ZIPs are in owner-only My Drive.

Run the 12 initial native adaptive arms with the exact F4C runtime, Actions run `49589278602` and artifact `16903721619`. For 2023 use `pilot/f3_original_2023.csv`. For 2024 use [the original-method book rebuild](../cp220/rebuild_f3_shadow_book.py) on the 2024 $100 receipts. Supply frozen F3 runtime artifact `16847329671` to verify the financial trace. Keep the same actual $100 wallet and 1×/2× costs.

```bash
DOTNET_GCHeapHardLimit=0x65000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=1 \
python cp220/run_f4_2023_ablation.py --plan pilot/f4c_pilot_plan.json \
  --manifest native/native_manifest.json --original-book pilot/f3_original_2023.csv \
  --runtime f4c/runtime --legacy-runtime f3/runtime --out ablation/2023 --jobs 3
```

Use the F4E runtime artifact `16937056927` only for the isolated cross-wallet comparison after the F4C financial arms. The opt-in candidate seeks comparable incumbent and challenger histories across independent shadow cohorts at the same prior dates. The new build passed 31 selector fixtures. Financial qualification is pending.

The [recovery script](../cp220/recover_f4c_historical_inputs.py) accepts the three private Library ZIPs. Use artifact `16752439849` for the checked CP136 recipe. Add `geometry_freeze.json` from `research/phase10m_10512_permanent_freeze/FREEZE_LOCK.json` at `64f4b0a992ec99d2c441b7e804a39bff5e2e3e34` and `cp117_profile.json` from `research/rizan_v8_unified_20261205/cp117_frozen/profile.json` at `8cc75f41eec185c204dd38487807287334c04585`. The reproduced input locks are authoritative. Python 3.12, pandas 2.2.3, numpy 2.3.5 and numba 0.64 were used.

This is research with $100 actual capital and leverage 1:200. Monte Carlo remains deferred during research. Production qualification requires native cTrader and the full risk, causality and prospective DEMO validation.
