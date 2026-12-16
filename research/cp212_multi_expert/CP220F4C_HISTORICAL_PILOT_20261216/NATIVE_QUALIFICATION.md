# CP220F4 historical qualification, 16 December 2026

The 2023 and 2024 controlled ablation matrices are complete. The 36 protected native donor arms were reused. Replay starts with USD 100 in one actual wallet at 1:200. Donor cash is shadow evidence only.

| Start | Candidate | 1× USD | 2× USD | Floating DD 1× / 2× |
|---|---|---:|---:|---:|
| 2023 | F3 control | 509.47 | 259.09 | 51.82% / 52.46% |
| 2023 | F4B | 30,826.99 | 17,935.35 | 56.47% / 56.62% |
| 2024 | F3 control | 19,543.86 | 15,101.12 | 55.91% / 55.38% |
| 2024 | F4B | 28,941.14 | 24,129.62 | 55.91% / 55.38% |
| 2024 | F4E over A+B | 32,444.26 | 27,317.77 | 54.19% / 53.90% |
| 2018 | F4B, same-start USD 100 cohort | 1,440,571.90 | 2,162.76 | 57.10% / 55.15% |
| 2020 | F4B, same-start USD 100 cohort | 808,584.40 | 120,134.85 | 63.22% / 64.88% |
| 2025 | F4B, transferred 2023/24 and same-start cohorts | 88.26 | 79.55 | 51.42% / 52.88% |

2024 expanded-book and standalone pairwise arms reproduce the F3 control. F4B and A+B have identical financial traces in both 2024 costs. F4E with cross-wallet disabled reproduces A+B financial traces, then its opt-in cross-wallet feature raises terminal balance at both costs. Maximum F4E margins in 2024 are 40.94% and 40.60%. Its 304 and 305 baskets are about 9.1 per month.

The 2023 A+B stress physical-prefix run removes future price rows, seed marks, market rows and donor evidence. The two runs match on orders, cash/equity, basket ledger and selector switches before 2025-01-01 UTC. See `NATIVE_QUALIFICATION_PROGRESS.json`.

The 2018 same-start cohort produces zero switches. Stress retains USD 2,162.76. The first divergent EURUSD intent precedes the first selector switch, after 18 equivalent order identities. The 2025 transfer also produces zero cohort switches. That result has the same balance as the reproduced F3 control with both costs and six selector switches. Additional shadow coverage alone has no measured benefit in these two tests.

Roll-forward status is in `ROLLING_BALANCES.csv`. The 15 F3 rows are historical baselines. Native challenger rows describe the tested evidence configuration for each start. Open rolling windows and continuous F4 qualification require terminal receipts. F4E is a research challenger. Production and controller-in-loop Monte Carlo qualification remain open.

Owner-only supplemental native receipt archive `RIZAN_CP220F4C_NATIVE_RESUME_EVIDENCE_20261216.zip` is 14,639,781 bytes and SHA-256 `8143a27a315993c6d10b9f6f6892a8ac706461c99ad3d94254fe55e53124d01e`. It supplements the exact inputs and 36-donor archive recorded in `EXACT_RECOVERY_GUIDE.md`.

The 2020 challenger reproduced both F3 controls and exceeded the drawdown threshold at both costs. The four original continuous input hashes passed. Native donor I at continuous 1× reproduced USD 2,730,925,883.614055, with 54.508707% drawdown and 45.669648% margin. The active continuous challenger still needs terminal receipts.

The supplemental qualification receipt archive is `RIZAN_CP220F4_NATIVE_QUALIFICATION_RECEIPTS_20261216.zip`. It records the additional accepted native receipts, including donor I continuous normal. SHA-256 `9f5bc94ab4de80f678576192ceb3ad5487bb9d4551f5e31fc615bdacb19d536c`. The detailed audits and source locks in this folder contain derived evidence and file digests.
