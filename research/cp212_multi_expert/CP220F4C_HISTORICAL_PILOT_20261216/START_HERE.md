# CP220F4C historical pilot

The previous research checkpoint is `3419a49a40d993e68b90ca21f66e4ff87be6726c`. This checkpoint records actual native donor parity and private input recovery. It does not certify an increase in adaptive financial performance. The frozen F3 full rolling matrix and continuous reconciliation remain available in [CP220F3_FINAL_20261215](../CP220F3_FINAL_20261215).

## Verified before cohort expansion

- The corrected XAU, EUR and BTC price prefixes, market daily, EUR seed and XAU seed all match the six existing historical input locks. The 2023 and 2024 experiment uses the same 2020-origin physical prefix and the existing cutoff of October 9, 2026 at 20:59 UTC.
- F4C reproduced the six exact start-2023, $100 standalone checkpoints for I, X and M under both 1× and 2× cost. Receipt hashes, profile hashes and results are in [EXACT_RECOVERY_GATE.json](EXACT_RECOVERY_GATE.json).
- Those six receipts reproduce the actual F3 2023 original book SHA-256 `33be9c3269744468e12d6e73ae285f5b5a740246c97144c368e2ae14732e0787` and 1,269 common daily marks.
- The private replacement handoff ZIP is `RIZAN_CP220F4C_EXACT_PILOT_INPUTS_20261216.zip`. It contains the pilot inputs, profiles, six protected receipts, the exact original book and the seed recipe references. The former 208,432,845-byte continuation ZIP did not materialize in this workspace. No raw price data, seed binary, shadow books, full native receipts or credentials are in this commit.

## Continue the historical experiment

Use the private ZIP or the two private ZIP parts listed in the gate manifest. Extract both parts into the same directory. Use the already-built F4C runtime, GitHub Actions run `49589278602`, artifact `16903721619`. Extract the ZIP with its `pilot/` and `native/` paths intact. The six accepted donor receipts resume without replay. Run [the cohort runner](../cp220/run_f4_native_cohorts.py) with the exact plan. Use three workers on a host with around 10 GiB of RAM; lower the count if pressuring memory.

```bash
DOTNET_GCHeapHardLimit=0x65000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=1 \
python cp220/run_f4_native_cohorts.py --plan pilot/f4c_pilot_plan.json --out native --runtime f4c/runtime --jobs 3
```

The remaining cohort runs use the predeclared 2023/2024 and $100/$500/$2500 matrix. Run the 2023 six-variant paired ablation after all 36 references are accepted. Supply native F3 runtime artifact `16847329671` with `--legacy-runtime` to verify order, cash, equity, basket, monthly and annual traces on the two control arms. A separate 2024 baseline can be reconstructed with the shared warmup and the same original book-builder algorithm. It has a distinct provenance from the previous 2024 checkpoint.

The [recovery script](../cp220/recover_f4c_historical_inputs.py) accepts the three private Library ZIPs. Use artifact `16752439849` for the checked CP136 recipe. Add `geometry_freeze.json` from `research/phase10m_10512_permanent_freeze/FREEZE_LOCK.json` at `64f4b0a992ec99d2c441b7e804a39bff5e2e3e34` and `cp117_profile.json` from `research/rizan_v8_unified_20261205/cp117_frozen/profile.json` at `8cc75f41eec185c204dd38487807287334c04585`. The reproduced input locks are authoritative. Python 3.12, pandas 2.2.3, numpy 2.3.5 and numba 0.64 were used.

This is research with $100 actual capital and leverage 1:200. Monte Carlo remains deferred during research. Production qualification requires native cTrader and the full risk, causality and prospective DEMO validation.
