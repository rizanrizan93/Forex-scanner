# RIZAN — Resume here first (CP212G)

Authoritative branch: `research/cp212-multi-expert-20261214`. Read this file, CP212G_TERMINAL.json and CP212F_RESUME_LOCK.json, then inspect the current branch HEAD and any newer terminal checkpoint. Never restart the research from an old conversation summary.

- Protected native baseline: CP212E terminal commit 51a58cbe5c3f2e54eb9fac46f4444b41bc052e8c. Build 56b3335e6a8bf2bdc6d3c970d3263e99a9b4aaa1; workflow 49404324826; artifact 16813898659.
- Existing six paired-cost fallback receipts are byte-identical by cost, exit 0. Reuse them. Do not rerun solely because a chat changed.
- Private resume bundle: RIZAN_CP212F_RESUME_BUNDLE.zip, 45692254 bytes, SHA256 4cc8c123c7eebfd4c9f9119c78d078d1d2e3910cd4aec02b378ef4239493d5df. Not uploaded to this public repository. Retain it privately and attach/materialize it if a new session cannot access it.
- Extract the bundle and run `python preflight.py`. A PASS means the existing runtime, inputs and receipts can be reused, not that a new replay was performed.
- Rebuild only if a required binary is missing/expired or source changes; use the pinned source and original build recipe with REPLAY flag, not an approximation. Do not reconstruct all donor engines as a default.
- If a full-period dataset or original reference is missing, report the exact missing item and hash; recover only that item. The private bundle includes 2012 data, not the whole 2012–2026 feed.

## CP212G — actual continuation (2026-12-15)
- Checkpoint: `CP212G_TERMINAL.json`, commit `12be8d61ba6641ba1d062d870b56710a7a1099f7`. This is a recovery/source-audit checkpoint, NOT a new financial terminal.
- Recovered original artifacts 16813898659 (runtime, all 187 manifest entries and DLL hash verified, local native selftest 11/11), 16663849578 (CP198C source, 47 manifest entries), and 16752439849 (CP136A input recovery recipe, 11 entries). Download only if absent. Do not rebuild protected runtime or rerun six old financial arms because of chat change.
- New staged optional provenance patch: `native_bridge/apply_cp212g_trace.py` at `fb041cba20f535de2cb18ad6c9bee78362eca4d4`. Not compiled or activated. Apply only after pinned CP212E patch and only for a new trace experiment. Build with REPLAY flag; confirm on/off receipt parity. Existing financial receipt schema and trading path are not intentionally changed.
- Source audit: XAU/EUR settled trade Origin defaults to GUARD47 rather than exact native signal family, and BTC ReferenceBalance=0; do not fabricate origin or wallet. CP212G attempt sidecar is not a fill or an independent shadow; reconcile with real settled order ledger and pinned hashes, require strict maturity before admission.
- Private bundle and 2012 input/profile not present in this session; Library/Drive searches did not locate bundle. Exact missing hashes in CP212G_TERMINAL.json. No new financial replay, MC or .algo; no promotion. Preserve CP212E baseline.

## Next research
CP212F audit: 49 unique paired M5 diagnostic observations; at a $100 wallet, maximum per-contract qualifying count is 3 (minimum 8), on noncanonical inputs. Do not invent or multiply observations. Generate paired native low-wallet contract evidence with provenance and strict maturity; compare actual enabled challenger versus protected baseline, normal and stress; preserve independent donor contracts. Complete single-wallet integration and rolling validation. No year-based routing. No change to LIVE, main or frozen branches.

## Fixed targets
One cBot .algo, one $100 shared wallet, leverage 1:200, XAU/EUR/BTC, no reset or artificial caps, 15/15 rolling paired profitability, 10 complete five-year starts 2012–2021 each $1M+, 2022–2026 partial through 2026-10-09T20:59:00Z, continuous $10B target uncapped, DD and MC P95 both costs <60%, margin <=50%, average 15 baskets/month. No look-ahead. Targets not guarantees.

At every terminal checkpoint, store the actual commit, build artifact, input and receipt hashes, tested arms and missing items. Update this resume index to the latest verified checkpoint. Do not label a fixture or partial receipt as a financial terminal. No live release until qualification.
