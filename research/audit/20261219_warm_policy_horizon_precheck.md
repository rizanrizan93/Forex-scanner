# A8 warm-recovery horizon precheck: 2018 and 2021 stress

Source: frozen commit `f2878471425b6371b384c1f88ba43677a5a83a83`, `qualify_medium.py`, `apply_warm_recovery.py`, and `A8_2018_2021_STRESS_DIVERGENCE.json` under `research/f3m_a7c`. Counted the birth year encoded in each divergent cohort ID relative to the main wallet start. Tested structural inclusion in the actual warm-policy cohort generator, which creates younger cohorts only at start +1 year.

| Start 2× | Trace divergence | Warm-policy consequence |
|---|---|---|
| 2018 | 4 added native switches use same-birth Y2018_C500 | Same-birth evidence bypasses the new age gate. A warm rerun may diverge earlier, but the gate does not directly reject these four selections. |
| 2021 | 18 frozen tail switches name cohorts born +2 years (5) or +3 years (13) | 0/18 of those named cohorts are even instantiated by the current first-anniversary recipe. The warm policy cannot reproduce those choices using the same cohort IDs. It could still reach a similar endpoint via different decisions. |

Same-birth first switch at 2×: 2018 `2018-04-05T10:15:00Z`, 2021 `2021-01-22T09:30:00Z`, both after the older-cohort 14-day window. That does **not** prove the warm policy would stay inactive; it can choose a different older-cohort action earlier.

**Split the experiments:** for 2018, run same inputs/fees against a prospective same-birth switch treatment, independently of younger cohorts. For 2021, compare the current warm policy with a predeclared general cohort-birth cadence across all starts, retaining strict prior-only eligibility and logging which gate actually fired. Do not hard-code 2023 or 2024 into a decision rule and do not treat the frozen endpoint as a counterfactual guarantee. This precheck uses existing traces and exact source bounds; no fresh price replay, live contact or order.