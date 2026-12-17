# F3 preservation: matched archive gate audit (2026-12-17)

Independent recomputation on 12 shared terminal arms of global A+B and birth-filtered A+B, from GitHub commit a00ba48007df5e9bdafcc667022edef795356a06 under CP220F4C_HISTORICAL_PILOT_20261216 (AB_GLOBAL_MATRIX_12_TERMINAL_20261217.json and AB_AGE_ALIGNED_TERMINAL_20261217.json). Join on start/end/fee; floor is each global row's frozen F3 terminal. Gate = balance >= F3 and floating DD <60% and margin <=50%. This compares archived summaries, not a new replay. Continuous and nine other rolling starts are not scored here.

| Start | Fee | F3 floor USD | Global USD | Global DD | Age USD | Age DD | Gate global / age |
|---|---:|---:|---:|---:|---:|---:|---|
| 2018 | 1x | 1440571.90 | 1440571.90 | 57.10% | 1440571.90 | 57.10% | 1 / 1 |
| 2018 | 2x | 2162.76 | 1580.91 | 57.72% | 2162.76 | 55.15% | 0 / 1 |
| 2020 | 1x | 808584.40 | 307137.47 | 62.94% | 808584.40 | 63.22% | 0 / 0 |
| 2020 | 2x | 120134.85 | 133.62 | 55.47% | 120134.85 | 64.88% | 0 / 0 |
| 2021 | 1x | 3678305.48 | 3678305.48 | 62.68% | 3678305.48 | 62.68% | 0 / 0 |
| 2021 | 2x | 19810.70 | 92850.16 | 63.72% | 19810.70 | 57.69% | 0 / 1 |
| 2023 | 1x | 509.47 | 255179.51 | 57.95% | 111052.59 | 61.62% | 1 / 0 |
| 2023 | 2x | 259.09 | 240434.08 | 58.77% | 159890.96 | 63.72% | 1 / 0 |
| 2024 | 1x | 19543.86 | 28941.14 | 55.91% | 28941.14 | 55.91% | 1 / 1 |
| 2024 | 2x | 15101.12 | 24129.62 | 55.38% | 24129.62 | 55.38% | 1 / 1 |
| 2025 | 1x | 88.26 | 88.26 | 51.42% | 88.26 | 51.42% | 1 / 1 |
| 2025 | 2x | 79.55 | 79.55 | 52.88% | 79.55 | 52.88% | 1 / 1 |

- Joint pass count: global 7/12, age 7/12, retrospective union 9/12. The union is a diagnostic upper bound for these observed arms, not a deployable routing policy.
- Both policies remove the 2023/2024 terminal inversion in both fee arms. Global is the only one of the two that also passes both 2023 risk gates; its 2023 ending balances are $255,179.51 and $240,434.08, versus $28,941.14 and $24,129.62 in 2024. Birth-filtering worsens both 2023 balances and both drawdowns relative to global.
- Neither branch can pass either 2020 fee arm even with hindsight selection between them. At 2x, global passes risk with $133.62, only 0.111% of the F3 floor. Age restores the $120,134.85 floor but misses the strict drawdown threshold by 4.88 percentage points. The 2021 normal arm also cannot pass using either branch.
- A distinct next experiment must test a new causal eligibility rule, not simply toggle this birth filter. Test 2020 at 2x as the early kill test and 2023 at both fees as the growth/risk guard; then the other matched controls and all 32 arms before promotion. Matching actual and shadow state is a hypothesis, not validated. Keep frozen F3 unchanged. Terminal ordering is a diagnostic, not evidence of superior generalization. No new Monte Carlo or LIVE evidence.
