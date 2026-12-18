# A8 rolling: joint growth and risk audit (19 Dec 2026 WIB)

Source: exact upstream commit `765d3b42ca12571adc36c21ac705e28e6d3335ca`, files `research/f3m_a7c/A8_NATIVE_MATRIX_STATUS.json` and `A8_SAMPLED_EQUITY_MC.json`. Joined 30/30 rolling rows by identical receipt SHA-256, start, cost and continuous flag; each published P95 also matched the maximum from the four tested block lengths. Continuous 1×/2× absent and not scored. Full 5-year starts: 2012–2021 (20 arms); 2022–2026 are partial (10 arms).

| Gate | Arms, all dates | Arms, full windows | Full windows passing both costs |
|---|---:|---:|---|
| Historical floating DD <60%, margin ≤50% | 24/30 | 16/20 | 7/10 |
| Historical risk + sampled equity P95 <60% | 7/30 | 5/20 | 2/10 (2012, 2014) |
| $1M, full windows only | n/a | 4/20 | 1/10 (2019) |
| $1M + historical risk + sampled P95 <60% | n/a | 0/20 | 0/10 |

**Sensitivity, not a proposed loosened gate.** Keep historical risk and $1M fixed, vary the strict sampled-equity P95 ceiling: 60%: none; 70%: none; 80%: none; 81%: none; 82%: none; 83%: 2019. 2019 is the only complete start with sufficient paired growth and historical risk, but its stress floating DD is 59.81% (0.19 percentage points of headroom), and sampled P95 is 80.75%/82.10%. Conversely the strongest paired growth among starts passing historical risk and sampled equity risk is 2012; stress $264,065.87 needs 3.79× to reach $1M. Keep separate controls for growth under stress (2012) and tail exposure without losing paired growth (2019). A 2022-only repair cannot close these full-window gaps.

Reproduce by filtering `start <= 2021`, grouping on `start` and requiring exactly costs `{1,2}`. Count arms before grouping; test both costs with all gates on the same hashes. No fresh price replay, strategy change, broker result or controller-in-loop Monte Carlo was run. Sampled equity P95 is a retrospective stress screen, not live loss probability.