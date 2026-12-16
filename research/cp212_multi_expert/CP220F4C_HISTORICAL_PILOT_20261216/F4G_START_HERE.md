# CP220F4G continuation — 16 December 2026

## Authoritative status
- F4E remains research incumbent. F4F **rejected for promotion**: independent native 2024 disabled controls exactly reproduce F4E (order/basket/cash/equity/monthly/annual/switch traces, 1x/2x).
- F4F enabled completed 2024–2026: $8,067.931258666934 / $13,264.52013537378 versus F4E $32,444.264229523174 / $27,317.769428364725. Both growth regressions; DD also increased. See [F4F_2024_ACTIVE_TERMINAL.json](F4F_2024_ACTIVE_TERMINAL.json) and [F4F_2024_DISABLED_PARITY.json](F4F_2024_DISABLED_PARITY.json). Do not repeat these four completed runs when exact receipts are available.
- The chat downloadable private receipt archive `RIZAN_CP220F4F_NATIVE_RESULTS_20261216.zip` is 1,766,440 bytes, SHA256 `282120bdf179213d5764644ceaa32ac5b1ca7f5b9983c6c084afda4fc40cc17a`. It has canonical accepted.json and raw receipts for all four runs. Not uploaded to Drive or GitHub. Derived terminal evidence is in GitHub.
- F4F start 2025 active terminal remains untested; full rolling/continuous, MC and production qualification remain open.

## Actual logged-state audit (not counterfactual financial claims)
2025 archived B_TRANSFER has six switches at both costs. The F4F hurdle would reject X→I on 17 Feb (edge 0.0616878674, hurdle ~0.1026), M→X on 29 May (edge ~0.0669, hurdle ~0.1097). Following original-path PnL after the latter switch was -$38.74 / -$34.65. These are descriptive segments, not projected avoided losses.
2024 F4E logged decisions: 8/23 normal and 6/20 stress would fail F4F. Key 26 Feb 2026 I→X paired edge 7.25%, F4F hurdle 40.20%; original subsequent segment PnL +$28,916.60 / +$24,493.34. Actual F4F terminal regression confirms the danger of the broad penalty, not causality of any single switch.
Reconstructing exact common prior marks showed the following worst paired incremental log-growth (28d-normalized) by horizon:
| Logged state | 14d | 28d | 84d |
|---|---:|---:|---:|
| 2025 fresh, Feb 17 | 12.67% | -4.67% | unavailable |
| 2025 fresh, May 29 | 40.76% | -33.53% | -18.16% |
| 2024 start, Oct 6 2025 | 17.89% | 9.36% | -7.66% |
| 2024 start, Feb 26 2026 | 11.53% | 5.03% | -1.94% |
2025 native standalone I $72.62/$73.44, X $119.10/$119.54, M $116.89/$117.32. Selection alone is not sufficient evidence of strong growth. Investigate broader protected donor library and small-wallet affordability without hindsight.

## New isolated research candidate F4G
`apply_cp220f4g_horizon_confirm.py` uses existing 28-day common-date anchor to require paired mid-horizon relative advantage when present; keeps cold-start path without mid anchor and all existing growth, readiness, margin and DD rules. No date routing, no leverage changes. F4F risk-edge OFF in F4G isolated comparison. This design is informed by the pilot and is NOT out-of-sample validated.
Build run 49731953718 SUCCESS; artifact 16968751214; DLL SHA256 `9d87008c55015724bbb5ea8f1375f7a151e5cd188a558841ed3ef9260f42cf34`; independent native selector selftest PASS 46 fixtures. Runner CI 49732043594 SUCCESS.
Runner now has `--horizon-confirm-runtime` and `--horizon-confirm-dll-sha256` (mutually exclusive with F4F flags). First compare disabled F4G runtime against F4E full financial traces, then active F4G against F4E both costs; do 2025 transfer and 2024 positive control. No promotion without paired growth/non-regression and risk gates. Do not extrapolate logged-state diagnostic to ending balance.

## Exact recovery (no repeating native donor arms)
Drive root has five private archives: PILOT_FX, PILOT_BTC_EVIDENCE, NATIVE_COHORT_RECEIPTS, NATIVE_RESUME_EVIDENCE and NATIVE_QUALIFICATION_RECEIPTS, all dated 20261216. All restored successfully in chat. 2024 plan SHA `68f32855c0b62e6ed3301b27ba4b9a7c8cc39986f089533dcd86df26df87feab`, manifest `9d5fff3a54a6ef3a10a962b3703999049151005127c779b1ba990db820e97153`. 36 native donor arms reproduce 2024 pairwise and cohort book SHA `20c6ff337a3802dc23052adf0680e2d001fcd6b4b5a1efee99be538d6587b526` and `caeae64d6f7c2c25775dfc1c1bac7880d338f0a0007d71c724250f65d8a57984`.
For 2025, extract archive under common root. Stage pilot XAU/EUR/BTC rows from 2022-01-01 through 2026-10-09 20:59 UTC, retain header, copy pilot seed and market daily and write macro_off.json as [] plus newline. Rebuild profiles using original_cp136a and prepare_f4_rolling_window.py recipe. All ten 2025 input hashes verified exactly against priority/2025/native/plan.json. Merge manifest order: native/native_manifest.json then priority/2025/native/native_manifest.json, primary Y2025_C100. Verified SHA `842b7c381f447054df16debf5a7dd026a2192ab2f64f260ef588db622d038296`. 42 arms reproduce transferred cohort SHA `9fc5b7a69731feb7367aea42bb81fa77bd05969d9593aba7be245b8d8123432b`. Original 2025 book SHA `3ff05a40d0601bc3d3a995fe21fd733a29cd39553db9302e0029945cad307b31`. F4E runtime artifact 16937056927, DLL `e66f628f2cf6b068882f7cfe5afca32b26b3979def55a11e47341f9cfd9e10ca`. Reuse existing accepted controls, rebuild missing F4E 2025 transfer raw receipts only if necessary. Use a new isolated out directory or copy the accepted baseline records preserving identity. Keep host concurrency at most 2 if memory-constrained.
No real tick or historical broker session certification; no production deployment. Growth-first, one actual wallet $100, leverage 1:200, DD <60%, margin <=50%, stress paired, no calendar routing. Full rolling 2012–2026 and continuous remain mandatory after candidate acceptance.
