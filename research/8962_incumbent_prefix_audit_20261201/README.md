# Independent 8962 incumbent contract-router decision audit

**Scope:** opt-in C# decision exports, not a financial replay. Tested the [pinned deferral runtime](https://github.com/rizanrizan93/Forex-scanner/actions/runs/46579571355) from commit 4bcd3f533cb173dde0d80893bc84d713e9cf093f. Verified the ZIP and every file in its SHA256SUMS, including NovemberReplay.dll. The early-sizing self-test passed but does not test contract application.

## Actual evidence

- Separate feeds physically ended in 2019, 2020, and 2023. Compared with a fourth export ending November 2026, all **1,279 / 1,533 / 2,253** shared decisions respectively were identical, including scores, eligibility, contract values, timestamps, and ordering. Counts include warm-up decisions and overlap across tests.
- After the archived June 2019 handoff the router proposed 170 non-default XAUUSD contracts; 12 through 2020, 96 in 2021, none in 2022–2024, 47 in 2025 and 15 in the partial 2026 period. EURUSD had zero non-default selections across 502 decisions. These are proposals, not fills, and may include rejected admissions or active baskets.
- A 2020 cutoff is suitable for an initial parity and friction check, but an extension through 2021 exercises substantially more post-handoff alternatives. Compare matched on/off at 1× and 2×, then match choices to actual applied contracts and accepted baskets. In particular, note which alternatives occurred while a basket or acknowledgment was pending and verify the original contract persists. This export alone has no basket deferral trace.

## Reproduction

Use the corrected XAUUSD/EURUSD/BTCUSD files and the unchanged profile pinned by the [integrated research freeze](https://github.com/rizanrizan93/Forex-scanner/blob/99f79dd58f46392f4ccde11fb423085eec986d27/research/8962_growth_core_integration_20261201/frozen_2742460110/FREEZE_LOCK.json). Verify their SHA-256 values before truncation. Create distinct output directories ending in `p2019/trial`, `p2020/trial`, `p2023/trial`, and `full/trial`. Preserve only prices strictly before 1 January of the year after each cutoff for all three feeds; include original 2011 warm-up. For the full export the original EUR core cache was installed from the November ZIP, and XAU was regenerated; both hashes matched the freeze. Every shorter export generated both core caches from its physical input prefix, with no full cache copied into it.

Run `NovemberReplay XAU.csv EUR.csv trial/receipt.json research 2012 ENDYEAR` from the respective output roots, with `BTC_INPUT` set to the matching BTC CSV, `MACRO_DATA` set to an empty JSON array, `RESEARCH_CONFIGS` set to the pinned profile, `RESEARCH_PATH=B`, `RESEARCH_CONTRACT_ROUTER=1`, `RESEARCH_CONTRACT_ROUTER_EXPORT_ONLY=1`. The observed runs used `RESEARCH_COST=1` for 2020/full and 2 for 2019/2023; the router independently scores both costs in each export. The host used `DOTNET_GCHeapHardLimit=0x180000000`, `DOTNET_gcServer=0` and `DOTNET_PROCESSOR_COUNT=2`. Compare reports with `python compare_exports.py ATTEMPT_ROOT`.

This validates stability to removal of the observed future raw inputs for this path, not out-of-sample strategy selection, full trading behavior, ability to hit a balance, or LIVE readiness. No private market data, decision rows, or trading ledgers published. No change to existing research branch or LIVE.
