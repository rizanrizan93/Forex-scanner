# RIZAN CP117 frozen bootstrap — resume here

Freeze ID: `RIZAN_CP117_10512_BOOTSTRAP_FROZEN_20261208`

## Source of truth for future ChatGPT / Work sessions

Read this branch, [FREEZE_LOCK.json](FREEZE_LOCK.json), [profile.json](profile.json), [cp103_bootstrap.py](cp103_bootstrap.py), [resume_cp117.py](resume_cp117.py) and the pinned terminal checkpoint before modifying the engine. Use GitHub as authoritative for versioned rules/configurations, not a conversation summary. Freeze lock commit: 76feaf6d2752680d9ff334e8fdda40ed42099de0. Preserve this branch and CP106/CP107; develop on a new research branch. Do not deploy to LIVE or change VPS/main.

The exact original CP117 2019 profile is 38 contracts covering 15 families. Input regeneration was tested locally against the original binary tapes, both seed hashes and the 365-day gate hash match exactly; both 2016 physical prefix checks pass. The original runtime and historical receipt hashes were verified. This is a historical research freeze, not live release.

## Recovery

Use Python 3.13.5, NumPy 2.3.5 and pandas 2.2.3. Obtain the canonical market data, SOURCE15 inputs and original V4 runtime from the user-side archives listed in the lock. The repository is public: raw market files, receipt binaries and complete runtime ZIP are not included in this branch. Runtime artifact 15477320101 is temporary; use the preserved recovery archive if expired. The archived runtime build reference is d25e7957e7399c9ad44722b072d4ed12cac994cf.

From the repository root, use the following commands (replace absolute paths with actual verified directories):
```bash
P=research/rizan_v8_unified_20261205/cp117_frozen
python "$P/resume_cp117.py" --inputs /path/to/corrected --source15 /path/to/source15 --runtime /path/to/runtime_v4 --output verify117 --prepare-only
python "$P/resume_cp117.py" --inputs /path/to/corrected --source15 /path/to/source15 --runtime /path/to/runtime_v4 --output cp117_2026_B1 --year 2026 --cost 1
python "$P/resume_cp117.py" --inputs /path/to/corrected --source15 /path/to/source15 --runtime /path/to/runtime_v4 --output cp117_2026_B2 --year 2026 --cost 2
```

Run B1 and B2 sequentially, use sufficient time/memory, and never overwrite an existing run directory. The 2026 extension retains the exact frozen 2019 seed and gate and extends only the feed/EndYear. The original paired handoff occurred in 2017; verify 2019 prefix parity before interpreting any later financial result. If hash verification fails, stop and recover the exact input. Full 2026 terminal results are not yet available.

## Mandate

Maximize geometric capital growth from $100 from January 2012, leverage 1:200, XAU/EUR/BTC continuous shared wallet, no reset, no artificial position cap, no minimum monthly basket. Retain profitable native geometry and compounding; do not replace the original growth engine with an incompatible allocator. $10B milestone, $1T aspirational, uncapped. Floating DD and MC P95 at both costs <60%; margin <=50%. Do not optimize with future trade outcomes. Historical fixed catalogue and gate do not constitute blind prospective qualification. Prepare for unseen 2027–2037 with causal selection; no promise of returns.

The paired CP117 2012–2019 results are $3,676,289.805845699 normal and $363,976.07784716686 stress. MC P95 60.4172% / 67.5489% fail the limit. Keep frozen reference, validate future candidates separately.
