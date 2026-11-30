# RIZAN Bull/Bear Compounding — 2026-11-30

Research only; initial $100, shared continuous wallet, no deposits or reset. Phase A 2012-2018; full historical cutoff 2026-11-13 03:00 UTC. No LIVE or R66 parity claim.

## Reproduction
- Original verified self-contained NovemberReplay runtime: Actions run 46264281966 artifact 15311268344. Module-specific research overlay: run 46326369238 artifact 15336560720; source commit c4cf5beef09c0aa7df298e904cc90a13b13573db, draft PR #927. Verify SHA256SUMS and run --early-risk-selftest.
- Restore private price inputs using existing restoration source and verify hashes in restoration_audit and native_phase_a_inputs/manifest.json. Do not publish raw prices. Physically truncate input for phase A.
- Decode exact phase A tapes from the corresponding SIGNAL_TAPES.md base64 blocks, verify compressed SHA-256, decompress into native_seed. PROFILE_REGISTRY.json and MODULE_PROFILE_REGISTRY.json preserve configuration and source hashes.
- For module profiles use research overlay and run_module_phase_a.sh. Profile HETERO_7700_G25F35 uses the same parameters for A/B and 1/2 costs.
- Run audit_bull_bear_20261130.py against completed phase-A native receipts. The full downloadable checkpoint includes the additional raw receipts, reproduction scripts and results, not private prices.
- 2012-15 training and repeatedly reused 2016-18 validation are not pristine independent out-of-sample. MC is closed realized daily cash return circular block bootstrap, not native floating-equity risk. Native path uses synthetic M1, not actual ticks. Cost2 does not double historical spread. A full adaptive two-way router and core hybrid remain unvalidated. No promotion to LIVE.
