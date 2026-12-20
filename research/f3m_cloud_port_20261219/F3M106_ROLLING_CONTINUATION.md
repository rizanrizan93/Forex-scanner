# F3M106 offline funding research continuation

**Do not rebuild or deploy the strategy.** Production v1.0.6 is unchanged. All new patches are research-only runners compiled in isolated GitHub Actions and executed locally with private price inputs. No live broker orders, journal edits, bridge service changes, or credentials.

## Verified inputs
Use `research/f3m_a4/restore_continuous_inputs.py` to reconstruct the four canonical hashes from the three private Library archives. They must match the A4 report exactly. BTC starts 2019; do not create earlier price data. The first preliminary two-month run used original pre-correction archive timestamps, is explicitly quarantined from frozen qualification, and must not be substituted for canonical outputs.

## Build lineage
- Production source checkpoint: F3M106 funding SDK candidate commit a5e60b405cb1cad3612db656ffdcfc505dc76a00.
- Canonical 2026 pilot build run 50651057791, artifact 17376396159.
- Rolling research-only harness patch: F3M106_OFFLINE_ROLLING_HARNESS.patch; build run 50653157119, artifact 17376868730.
- Static observed broker-contract sensitivity patch: F3M106_OFFLINE_CONTRACT_CONTROL.patch; build run 50653860656, artifact 17377640702.
- All artifact runners are for offline testing only; do not import the work.algo contained in their build output.
- Use a .NET 8 runtime to run F3mPortTests.dll; no SDK required when using the compiled runner.

## Replay invocation
Use run_rolling_matrix.py with private canonical data, a compiled rolling F3mPortTests.dll runner, .NET 8 executable and requested birth years, worker limits appropriate to the machine. Each birth runs 4 independent primary wallets: two funding schedules x two fee factors, shared only with immutable causal shadow evidence. Per-year cutoff is min(start+5 years, 2026-10-09 20:59 UTC). Keep output receipts private; publish only verified aggregates and hashes.
- Early 2012–2021 research starts regenerate priors from source history, because the cloud port only has certified bootstrap checkpoints starting 2022. They are not full live-port parity certifications.
- Approximate static leverage 200/200/50 with supplied minimum steps. Latest read-only observed broker contracts include BTC pip size 1 and maximum 10; static-contract control tests the effect. Actual dynamic tiers, broker spread/tick history and stop-out liquidation remain unqualified.
- Native historical OHLC path is synthetic (not real ticks). Cost stress doubles modeled commissions/slippage, not spread. No annual balance reset or strategy parameter optimization.
- `summarize_rolling.py` reconciles contributions, basket PnL, order PnL, settled sizing cash, deposit counts, and terminal positions. Count only successfully completed arms.
- `mc_equity_block_diagnostic.py` is non-certifying weekly-block bootstrap of hourly unitized portfolio equity, not controller-in-loop MC. Do not represent it as actual live P95 certification.

## Frozen comparison
2026 $100 comparator is exact against A7C published summary and selector switch trace in both cost arms; warm A8 2026 metrics agree. See F3M106_FROZEN_CONTROL_2026.json. Perform corresponding comparisons for 2023/2024 with A8_WARM_RECOVERY_2023.json / A8_WARM_RECOVERY_2024.json. Other warm-policy windows are newly measured; earlier matrix is a separate policy reference.

## Current deployment evidence
Read-only audit run 50653390768 observed READY, broker equity/balance zero, no positions or order claims, actual account StopOutLevel 20%. Owner alone controls Order. Do not submit orders or change instance state. Do not claim deposit safety, live execution qualification, or guaranteed growth.

## Report
F3M106_ROLLING_FUNDING_REPORT.json is incremental and distinguishes canonical actual results from provisional input-uncorrected pilot. Count 60 canonical arms only when all receipt validations pass. F3M106_CANONICAL_MARGIN_SCREEN_20261220.json is price-only capacity, not financial backtest.

## Diagnostic 2017 and static contracts
- Initial 2017 run failed with BTC_ORDER_NOT_CONFIRMED before completing any primary arm. Do not label 2017 as passed or assign an ending balance from the failed run. The research harness's exact floor-based volume grid check can incorrectly reject valid multiples (0.29/0.01 = 28.999999999999996). A separate diagnostic build changes only the grid-validation predicate to compare with the nearest integer grid multiple and logs discrepancies/other rejections. It does not change native sizing or broker execution. Patch F3M106_OFFLINE_GRID_DIAGNOSTIC.patch, build 50655213966, artifact 17377453455. Re-run failed 2017 separately, check PILOT_GRID_PRECISION and PILOT_REJECT logs, and retain original failure as evidence. Use diagnostic variant only for failed windows, not blanket replacement.
- Static contract control 2026 complete, four receipts reconcile. Exact primary order ledger, switch trace, funding flows and financial ending results match the nominal leverage model. Margin metrics differ slightly. There were no BTC primary trades; does not qualify BTC execution. See F3M106_STATIC_CONTRACT_CONTROL_2026.json.
- Local workspace runners are queued, but continuation must verify actual files/progress rather than assume background sessions persisted. If interrupted, preserve completed receipt results and run missing windows only.

## 2026-12-21 morning continuation (WIB)
- Completed 2015 four arms, 24/60 total reconciled. $50+$50 normal/stress: 1730.8529575738917/410.53050306961023. $100: 1626.1692316404988/492.62525068662694. 2015 stress differs slightly from earlier-policy reference 492.7101287707568; basket and switch count agree, financial and DD/margin metrics do not exactly agree. No claim of exact parity. 2015 primary normal has simultaneous EUR/XAU/BTC portfolio accounting with up to two symbols active (not artificial separate wallets). 2015 and 2025 diagnostic MC P95 exceed 60%. Report committed.
- Workspace suspension interrupted the incomplete processes; their partial logs preserved under interrupted-20261221. Resume only years 2016–2024 using previously compiled grid-diagnostic runner, six workers, command `python run_rolling_matrix.py --runner grid-audit-runner/F3mPortTests.dll --dotnet toolchain/sdk/dotnet --data ../replay-input/canonical --output rolling-grid --workers 6 --years 2024 2023 2017 2019 2016 2022 2018 2020 2021`. This is the same native strategy with corrected offline grid validator only. Run variants tagged; compare and MC scripts now choose complete four-receipt folders including rolling-grid. 2019 diagnostic logged the original false rejection of 0.29 BTC and crossed failing point; full replay not yet complete.
- Morning read-only audit 50687819963 and follow-up 50688164210: bridge active, F3M106_Yes_V4 journal head 2666 ready history exists but last tick 05:03:31 WIB and lease expired. No claim or result; last recorded broker balance/equity 0, not a current broker quote. Owner asked for cTrader Cloud status and F3M_FAULT journal text. No service or financial journal modifications. Audit file F3M106_READONLY_AUDIT_20261221_0521WIB.json. Order=No uses isolated paper wallet, so real broker equity must be checked in UI or a verified read-only observer, not the paper balance. Do not enable orders pending diagnosis.
