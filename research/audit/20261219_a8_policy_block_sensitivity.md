# A8 2023/24: tail-risk sensitivity across three selector policies

Re-checked frozen commit `f2878471425b6371b384c1f88ba43677a5a83a83`. Joined separate financial and sampled-equity files by start, fee and exact receipt digest. For each policy/start/fee, compared the existing four bootstrap block configurations (12/24/48/96 observations, 4,000 paths each). No new replay or resampling.

| Policy | Start | Fee | Ending balance | P95 range | Fraction of sampled paths above 60% (range by block) |
|---|---:|---:|---:|---:|---:|
| Same birth | 2023 | 1× | $509.47 | 75.02–76.30% | 27.18–32.17% |
| Same birth | 2023 | 2× | $259.09 | 78.09–80.77% | 35.23–41.83% |
| Same birth | 2024 | 1× | $28941.14 | 75.71–82.46% | 44.52–58.85% |
| Same birth | 2024 | 2× | $24129.62 | 75.83–81.17% | 43.05–57.80% |
| Warm recovery | 2023 | 1× | $255179.51 | 78.59–81.44% | 55.83–61.70% |
| Warm recovery | 2023 | 2× | $240434.08 | 82.27–83.84% | 71.78–73.25% |
| Warm recovery | 2024 | 1× | $28941.14 | 75.71–82.46% | 44.52–58.85% |
| Warm recovery | 2024 | 2× | $24129.62 | 75.83–81.17% | 43.05–57.80% |
| Drought | 2023 | 1× | $30829.19 | 81.66–83.35% | 65.13–68.45% |
| Drought | 2023 | 2× | $211185.80 | 81.92–83.41% | 65.97–68.88% |
| Drought | 2024 | 1× | $19318.98 | 76.71–82.50% | 47.88–59.73% |
| Drought | 2024 | 2× | $18513.00 | 76.49–82.19% | 48.75–58.75% |

0/48 configurations pass the 60% P95 screen. At 2023 2×, warm recovery increases P95 relative to same-birth under **all four** block lengths, by 1.50–4.70 percentage points. The lower growth drought policy did not close that risk gap and lost 2024 balance. This rules out selecting a favorable block size to clear these 2023/24 receipts; even the minimum exceeds 60%. Treat the historical balance repair as separate from risk qualification. Next isolate exposure by basket and overlapping positions around observed drawdown peaks before tuning another cohort-switch gate. Block configurations reuse the same historical information; path fractions are not independent results or live loss probabilities.