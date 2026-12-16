# CP220 paired start audit, 2023 and 2024

Each launch starts with a fresh USD 100 wallet at 1:200. The 2023 and 2024 adaptive comparisons share byte-locked physical XAU/EUR/BTC prices, warmup, seed tape, market data, frozen cohort manifest and the same configured cutoff of 2026-10-09 20:59 UTC. The strategy profile and flags are identical across starts after removing only the diagnostic year and profile ID. The primary and cohort books reflect the respective launch. Starts 2022–2026 are partial windows.

| Engine | 2023 normal | 2023 stress 2× | 2024 normal | 2024 stress 2× |
|---|---:|---:|---:|---:|
| Frozen F3 | $509.47 | $259.09 | $19,543.86 | $15,101.12 |
| F4A+B | $30,826.99 | $17,935.35 | $28,941.14 | $24,129.62 |
| F4E | $6,742.50 | $30,075.84 | $32,444.26 | $27,317.77 |

F3 later-to-earlier ratios were 38.36× normal and 58.29× stress. F4A+B brought them to 0.94× and 1.35×. F4E ratios were 4.81× and 0.91×. The F4E disabled controls at start 2023 reproduced A+B on both costs across orders, cash, equity, baskets, monthly, annual and ending balance. The additional cross-wallet fallback produced a 78.13% normal regression at start 2023, including a 60.67% floating DD, and retained growth on the stress path.

In the common 2024 calendar section of the A+B stress tests, the 2023 launch entered January carrying USD 184.71 and mode M. The fresh 2024 launch carried USD 100 and mode I. The first post-overlap order was BTCUSD in the first launch and EURUSD in the second. Compounding and inventory state already differed when the common segment began. Read [the audit](ADJACENT_START_AUDIT_2023_2024.json) for the first differing filled orders, prior wallet snapshots, selector evidence dates and matched-age diagnostics. A later launch can outperform an earlier launch under an identical physical data contract because the strategies start with different state at their common calendar boundary.

F4U has a preregistered paired native capital-scale gate, built in [Actions run 49817164506](https://github.com/rizanrizan93/Forex-scanner/actions/runs/49817164506). Runtime artifact ID 17008173284, ZIP SHA-256 `afb056c211e768d14ac312b5c134c878d87058d0fbf974c0325dd0bf57029353`, DLL SHA-256 `2d46009f6203e7813133a944ac5be82012332a806e3bfdfd6da266e0f01bee0e`. The build passed all 37 growth-selector fixtures. [Preregistered financial comparison](F4U_CROSS_WALLET_SCALE_PREREG.md).

[Rolling balance comparison for starts 2012–2026](ROLLING_BALANCE_COMPARISON_2012_2026.csv) provides separate columns for frozen F3, diagnostic F4S, and available adaptive F4E/F4U arms. Empty entries await terminal receipts. The first F4S stress pair also showed a material 2023–2024 launch gap in the other direction, USD 43,311.34 versus USD 53.02. It remains diagnostic. The two starts share the October 2026 cutoff. F4S uses the longer physical warmup and a standalone strategy configuration.


[Verified F4U start-2023 results and executor resume checkpoint](F4U_2023_RESUME_CHECKPOINT.md). F4U failed historical non-regression on both 2023 costs against the A+B reference.
