# A7C: separate actual historical drawdown from equity-bootstrap risk

Joined the [16 completed matrix rows](https://github.com/rizanrizan93/Forex-scanner/blob/a3ac58e0941534008ae878235363d951cd98c6ef/research/f3m_a7c/A8_NATIVE_MATRIX_STATUS.json) to the [sampled-equity report](https://github.com/rizanrizan93/Forex-scanner/blob/a3ac58e0941534008ae878235363d951cd98c6ef/research/f3m_a7c/A8_SAMPLED_EQUITY_MC.json) on window, fee and exact receipt SHA-256. Recomputed the worst P95 of block sizes 12, 24, 48, 96. All 16 hashes and reported maxima agree. No new replay or bootstrap was executed.

| Start | P95 at 1x | P95 at 2x | Both below 60% |
|---|---:|---:|---|
| 2012 | 51.30% | 55.35% | Yes |
| 2013 | 58.01% | 66.46% | No |
| 2014 | 57.57% | 57.88% | Yes |
| 2015 | 63.69% | 66.63% | No |
| 2023 | 76.30% | 80.77% | No |
| 2024 | 82.46% | 81.17% | No |
| 2025 | 69.79% | 70.97% | No |
| 2026 | 58.35% | 57.66% | Yes |

All 16 pass observed floating DD and margin. Only 7/16 pass the sampled-equity threshold; only 3/8 starts pass at both costs (2012, 2014, 2026), of which 2026 is partial. Only 14/16 preserve the frozen Medium balance. The autonomous 2024 path matches that balance, but still has 82.46%/81.17% sampled P95. An apparent 2023 growth repair therefore cannot be the only qualification criterion. Controller-in-loop MC has no observations here and neither continuous arm is terminal. Sampled P95 should be treated as a separate screen, not a substitute for re-executing controller and sizing behavior.

[The cohort audit](https://github.com/rizanrizan93/Forex-scanner/blob/a3ac58e0941534008ae878235363d951cd98c6ef/research/f3m_a7c/A8_2023_COHORT_COVERAGE.json) separately identifies zero usable supplemental switches on the same-birth 2023 path, versus one older-cohort and 21 younger-cohort switches in the archived baseline at each fee. Evaluate pre-existing donor history and newly seeded cohorts separately, before testing the combination; a single birth rule can be causal while still failing growth or risk. Keep the 2024 path as an adjacent non-regression guard; then evaluate sampled risk and eventual controller-in-loop risk with the same accepted receipts. Do not promote A7C to LIVE.
