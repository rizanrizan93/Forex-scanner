# R66 Phase A recovery checkpoint — 2026-11-29
Status: PARTIAL_RECOVERY / INDEPENDENT_RECONSTRUCTION / NOT ORIGINAL R66.
Do not deploy or claim parity.
Historical reported target: USD100 -> USD1,864,411.39, 2012–2018, DD proxy 42.76%, 1,116 trades. Original archive RIZAN_R66_PHASE_A_FUTURE_REGIME_EVIDENCE_20261128.zip, exact strategy source, module registry, parameter vectors and original ledger remain unavailable. No fabricated handoff.
This checkpoint preserves the actual failed independent OHLC screen (144 portfolio configurations, 2 cost scenarios); best cost1 USD132.62795735104402, cost2 USD100.86900378231311; neither reaches original benchmark or frequency target. DD is a conservative excursion bound, not native floating DD. No new financial run in this commit.
## Reproduce
Python 3 with numpy, pandas, numba. Keep private archive outside Git. The historical scripts expect /mnt/data/rizan_inputs/RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip; archive SHA256 8aede88d0be49ac8f134ad983d00ae67313fca35edd676f903b7d6b6016a3ecb. Run python rizan_r66_reconstruction.py from this directory. Output at /mnt/data/RIZAN_R66_APPROX_RECONSTRUCTION_20261129.json.
## Recovery gates
Recover original archive or exact source and parameters; verify hash; reproduce Phase A from USD100, one wallet, no deposits/reset, then continuous 2012–2026 with R28/R10/V8 only if strategy source is recovered. Require native C# A/B price paths normal and doubled costs, actual floating equity DD <60%, 15 filled baskets/month on average, and Monte Carlo. No changes to LIVE or main.
See existing research/fixed_basket_replication/R66_PHASE_A_RECOVERY_TARGET_20261129.json and research/r9_r10_local/ALGO_R30_ADAPTIVE_REGIME_EVIDENCE.json for historical predecessor evidence; neither proves R66 parity.
