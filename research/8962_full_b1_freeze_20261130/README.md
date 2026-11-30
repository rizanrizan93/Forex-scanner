# RIZAN_8962_FULL_B1_FREEZE_20261130

Frozen research benchmark: USD 2,536,783,493.7543283, native C# synthetic M1 B1 only, 2012-01-01 to 2026-11-13 03:00 UTC, initial USD 100, leverage 1:200, continuous shared wallet, no additional deposits. Floating DD 56.98613801239533%, 2,654 baskets, 14.8268156424581 baskets/month, PF 2.0554440783328536.

Original immutable freeze commit: 13a6a1ca74da1ceab99c69e6757f2b814282d6ee.
Profile: COMPOUND_8962_8952_D1_756_B.
Native source build commit: 03e574f523c4bf63ca42520a94472af1dc3130ad.

## Resume research

1. Read [FREEZE_LOCK.json](FREEZE_LOCK.json), [original audit](RIZAN_8962_FULL_B1_AUDIT_20261130.json), and [exact encoded source/profile transfer](EXACT_EXIT_COMPOUND_SOURCE_TRANSFER.md).
2. Restore full price inputs and strategy tapes using locked supporting source references. Validate every SHA-256 against the lock/manifest. Recover the original compressed receipt from private archives, and verify its recorded hash before claiming independent receipt verification.
3. Rebuild pinned native C# runtime and independently reproduce B1. Keep original benchmark and growth core unchanged as controls. Run A1/A2/B2 and real-tick/capacity stress validation before any production promotion.
4. For new research, branch from the immutable freeze commit, do not overwrite the locked benchmark.

Phase A comparison: 2018 ending balance USD 155,096.71. Candidate 10512 is a separate phase-A experiment, not an integrated replacement already proven at USD 2.5B.

## Limitations

Archived native result, not a new replay or live broker performance. Original raw compressed receipt not independently recovered/rehashed in this freeze. Full tape regeneration and private raw data are required for independent replay. Margin observed 50.9093%, 7,415 missing active-instrument minutes; frequency slightly below 15/month. A1/A2/B2 pending, no independent OOS, no market-capacity certification. Archived Monte Carlo used realized daily cash; DD >=60% in 28.8% (20-day blocks) and 14.6% (60-day blocks) of sampled paths. No LIVE cBot or VPS changes.

This branch is a permanent research reference, not a production cBot release.