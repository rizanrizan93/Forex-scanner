# RIZAN_PHASE10M_MILLION_10512_20261130 — permanent research recovery index

Status: historical research benchmark only; do not deploy to LIVE. Do not mutate the freeze branch when beginning new experiments; branch from its final commit. Target $10m Phase A has not been met.

## Evidence and immutable lineage

- Verified reconstruction/build commit: `d309e56d4fa10565c845b40700d14cc7cf08726a`.
- GitHub Actions run [46440483601](https://github.com/rizanrizan93/Forex-scanner/actions/runs/46440483601): successful static checksum verification and rebuilt C# runtime early-risk selftest. Artifact 15388473395 is temporary; rebuild recipe remains in repository.
- [Permanent freeze lock](phase10m_10512_permanent_freeze/FREEZE_LOCK.json), [exact profile](phase10m_10512_permanent_freeze/profiles.json), [historical restore](phase10m_10512_permanent_freeze/restore_10512.py), [signal generators](phase10m_10512_permanent_freeze/signal_generators.py), [private input reconstruction](phase10m_10512_permanent_freeze/prepare_inputs.py).
- [Original native audit](phase10m_million_factorial_10400_20261130/NATIVE_MILLION10512_AUDIT.json), commit `16f51bdd7fd634e8c198c11cfbd971a7697ae8d8`.
- Pinned native source commit `03e574f523c4bf63ca42520a94472af1dc3130ad`; original native replay artifact 15337969498. The rebuilt runtime passed selftest but is not asserted byte-identical to the archived binary. The full financial replay receipts remain the previously executed runs, not a fresh replay on the rebuilt binary.

## Exact restore verified in a separate directory

All three data input hashes matched after reconstruction from the private archives. Fresh recovery using the actual downloaded GitHub Actions artifact reproduced both tapes and the profile exactly:

| Item | Rows | SHA-256 |
|---|---:|---|
| EUR tape | 2043 | `6237dae063f6d60aad9e178c66bc22e5d7caf70f361cce89cf8b4632c49c7160` |
| XAU tape | 1168 | `4a13b7b772354515d625965c9be90bb240074d8cfe18be73c6e92beaaae6b0d3` |
| Profile | 21 risk-specific configurations | `404e38a88b0a9c40001d24d65ae4121856fc21766afc70e98b57df990fd02021` |

The archive downloaded from the successful rebuild run has SHA-256 `1e47abd38f35f9896a457cd39bb6973bf6b20db48aef77ac3f28160e716015c8`. The original private price archives and the 190,780,155-byte research checkpoint ZIP are not uploaded to GitHub. The ZIP retains complete screening scripts, grids and raw native receipts.

## Reproduce

From the checked-out freeze repository, with Python 3.13.5 and numpy 2.3.5/pandas 2.2.3:

```sh
python -m pip install numpy==2.3.5 pandas==2.2.3
D=research/phase10m_10512_permanent_freeze
python "$D/restore_10512.py" --verify-static
python "$D/prepare_inputs.py" /path/to/private_archives /path/to/phase_a_inputs
python "$D/restore_10512.py" --inputs /path/to/phase_a_inputs --output /path/to/restored
```

The three original private archive names and hashes are in FREEZE_LOCK.json. Keep them backed up. Restore the original runtime from the complete research archive (or rebuild it using the workflow `.github/workflows/phase10m-10512-permanent-freeze.yml`). To replay, use the original Native C# NovemberReplay CLI with the exact recovered tapes/profile and checked inputs, `SEED_DATA=/path/to/restored/native_seed`, `BTC_INPUT=/path/to/phase_a_inputs/BTCUSD_M1.csv`, `MACRO_DATA` pointing at a JSON file containing `[]`, `RESEARCH_CONFIGS=/path/to/restored/profiles.json`, `RESEARCH_PATH=A` or `B`, and `RESEARCH_COST=1` or `2`. Command arguments: XAU CSV, EUR CSV, unique output JSON, `research 2012 2019`. Use separate output paths for all four scenarios; never replace historical receipts.

## Historical benchmark

$100 initial, 1:200, single basket, continuous wallet, existing volume cap. B1 $1,094,821.5155, floating DD 27.345769%, open risk 4.243665%, margin 48.811482%, 1714 baskets. Worst four-scenario DD 35.376801%. Frozen historical admission vectors are not a live causal selector. Results are synthetic M1 Native C#, retrospectively selected; no independent OOS, broker real-tick or 2012–2026 continuous challenger validation. Research only. Frozen V1 LIVE, cBot V0.2 and VPS remain unchanged.
