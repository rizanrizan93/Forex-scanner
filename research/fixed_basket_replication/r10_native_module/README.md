# R10 recovery: native handoff, research only

The R10 Addon Python package was rerun locally (128 configurations, 256 fixed-ledger evaluations, 59 passes). The eight source blobs in ../r10_addon match the locked package exactly. This does not establish original R10 Addon parity: the original archive and full kernel are missing. Do not commit private price data or enable LIVE.

All three original corrected M1 input files were restored byte-identically in the current research environment. See INPUT_RESTORATION_RECEIPT.json. XAU/EUR have warmup from November 2011, BTC begins January 2019; all end November 13, 2026 02:59 UTC. To reproduce in Work, obtain the four private archives listed in the receipt and run ../native_baseline/restore_native_inputs.py --archives <private-dir> --output <restored-dir> using pandas 2.2.3 and numpy. Verify all three SHA256 values.

## A. Compile and test independent C# R10 module port

Use .NET 8 SDK. Run bash run_verified_inputs.sh <restored-dir> <output-dir>.

This runs a synthetic fixture then four financial tests: recon risks XAU 1%, EUR disabled, BTC 3%; v2 risks XAU 2%, EUR 0.5%, BTC 2%; both costs 1x and 2x. Both profiles start USD100 in 2012, continuous wallet, 1:200. Price-derived signals use completed contiguous H1/H4 buckets and causal M1 execution. Report modeled floating equity DD, actual admissions/settlement, margin, ledger residual, monthly trades. Mark-to-market uses simultaneous adverse-first OHLC extremes, not actual ticks; spreads, funding, broker capacity and stopout are assumed. This independent port excludes incumbent R10 core and old BTC269, so its balances must never be represented as the historical $1.031T or $2.825T full R10 benchmarks. No historical C# run or successful build verified in this session.

## B. Rebuild verified original native baseline

From repository root run bash research/fixed_basket_replication/native_baseline/build_isolated.sh. It verifies immutable original trees and V8 patch, builds NovemberReplay.dll, and runs fixture tests. The original V8 reference is 2019–2026, separate from R10. Reproduce same source, data, original seed/caches and profile first; consult research/v8_native_10b/REPRODUCE.md. The recovered seed generator has hard-coded >=2019 gating, so any 2012–2018 extension must be separately implemented and verified as a different experiment. Do not pass earlier dates and claim coverage without verifying actual signal gates.

## C. Full R10–R21 remains blocked

Full R10 needs native adaptation of each original core basket sizing, risk and admission plus all three V2 addons and old BTC269; run matched controls/ablations. R13-R21 recovered manifests retain original vectors and historical evidence, but full original kernels, module tapes and exact semantics are still absent. Do not call any of these a full native replica or substitute the V8 control silently. Do not calibrate to terminal cash with future knowledge.

Native promotion gate: continuous $100, no reset/deposits, verified broker specs, actual floating DD <60%, mean >=15 baskets/month, reconciled cash/orders and zero unresolved positions, verified data coverage, chronological holdout, multiple cost/price paths and Monte Carlo with causal re-execution. Synthetic fixture does not count as historical replay. Preserve all results, including failures.

CI workflow .github/workflows/r10-recovery-native-build.yml is build/fixture only. The GitHub hosted runner does not have the private datasets. No changes to main or cBot LIVE.
