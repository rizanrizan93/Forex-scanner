# A7C 2018 stress exception is not a younger-cohort switch

Independent classification of the [published 2018 native summary](https://github.com/rizanrizan93/Forex-scanner/blob/ccadce689e11d857a2a4596e297d6fcac24e6196/research/f3m_a7c/A8_MEDIUM_2018.json). The two fee arms make the first four mode changes at identical timestamps (I→X→I→X→M). At the fourth, normal and stress shared wallets already differ ($91.67 and $69.07). Normal makes no later changes; stress makes a primary M→X change on 16 July 2019, plus four cohort-assisted changes between November 2019 and February 2020. All four use **Y2018_C500**, born the same year as the main wallet. No supplemental younger cohorts run in this test.

| Stress fallback transition (UTC) | Wallet | Cohort |
|---|---:|---|
| 2019-11-28 X→I | $601.73 | Y2018_C500 |
| 2019-12-12 I→X | $487.57 | Y2018_C500 |
| 2020-01-03 X→I | $412.95 | Y2018_C500 |
| 2020-02-25 I→X | $397.84 | Y2018_C500 |

Archived F3/frozen Medium ended 2018 stress at $2,162.76 and 55.15% floating DD; the A7C result is $1,110.19 and 56.91% (−48.67%, +1.76 percentage points), with 446 vs 442 baskets. Normal remains equal to the archived result at $1,440,571.90. The first-four comparison is **within A7C costs**, not a claimed exact switch-log match to the archived F3 receipt.

For a distinct replay, compare primary/fallback, both fees, without changing price, birth schedule or order geometry. A younger-only gating experiment does not directly target any of the four observed stress switches; it could still change other paths when new cohorts exist. Test same-birth evidence state and paired-cost wallet alignment separately, with 2023/24 and 2019 as preservation guards. Wallet movement between decisions includes other activity; this is not a P&L attribution to individual switches. No path is qualified for LIVE by this audit.
