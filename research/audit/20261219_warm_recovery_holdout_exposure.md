# A8 frozen warm recovery: holdout exposure audit

Source: exact commit `7112c5d970b539daab81831cc0a1f9bd4cf4e23f`, `research/f3m_a7c/A8_WARM_RECOVERY_{2023,2024,2026,MC}.json`. Matched all six sampled-equity rows on receipt digest, start and fee. Freeze ref points to `f2878471425b6371b384c1f88ba43677a5a83a83`.

| Start | Cost | End | Historical floating DD | Sampled equity P95 | Older selected | Younger selected |
|---|---:|---:|---:|---:|---:|---:|
| 2023 | 1× | $255179.51 | 57.95% | 81.44% | 1 | 21 |
| 2023 | 2× | $240434.08 | 58.77% | 83.84% | 1 | 21 |
| 2024 | 1× | $28941.14 | 55.91% | 82.46% | 0 | 0 |
| 2024 | 2× | $24129.62 | 55.38% | 81.17% | 0 | 0 |
| 2026 | 1× | $293.58 | 44.84% | 58.35% | 0 | 0 |
| 2026 | 2× | $287.29 | 45.41% | 57.66% | 0 | 0 |

Count only switches with a named cohort whose recorded birth year differs from main; same-birth or unnamed decisions are not counted. Both 2023 arms first switch through Y2021_C100 and later use Y2024_C500 for 21 switches. Both 2024 and 2026 arms preserve the benchmark, but neither has an older or younger cohort selected. The source sets `recoveredWarmStart` on an accepted older-cohort switch and then allows eligible younger cohorts. Thus 2024/2026 are useful non-regression controls when that mechanism is not activated, not independent observations of its activated performance. This does not prove that eligible older evidence was absent: the public trace has winners, not all opportunities.

**Next replay discrimination:** prespecify 2018 2× as stress target, repeat with 1× guard. Log whether the initial 14-day warm-start path activates; if it remains inactive, report the outcome as a guard/control, not independent recovery validation. Add 2021 1×/2× as a second stress-sensitive scope without adjusting the horizon or thresholds after seeing endpoints. Same input locks, both fee paths, one $100 main account per arm. Controller-in-loop MC, real broker feed/decision parity and all remaining same-policy starts are open. No fresh replay or broker order was run for this audit.