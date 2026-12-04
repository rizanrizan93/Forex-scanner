# RIZAN V7 CP05 research only

No production or broker operations. Parent V4 frozen cf614945f66a515cdf964b294b068dad2a2ce08c; branch research/rizan-v7-v4-evolution-20261204; initial HEAD 113d22366e30f0fa100434556a2847c64b7e4414. All native runs use existing self-contained C# binaries, not a newly compiled concurrent allocator. The pair of bootstrap diagnostic profiles deliberately uses the original V4 guard and **no V5 authority** in the physical-prefix runtime. Their raw balances must not be treated as a comparable improvement versus the V5-authority UCB10 result. All full runs enable the native V5 authority, STATIC08 and UNCAPPED40. No independent OOS, no broker capacity certification, no real-tick execution. Base8400 membership inherited historically selected families. The recovered price files are byte-identical to canonical hashes, while the reconstructed compressed archive is a new package, not the original tar.zst archive.

## Repeat actual experiments from archives in a clean isolated directory

Use Linux x64, Python with numpy, pandas and numba, unzip, tar and zstd. Extract CP05 evidence archive into a scratch root containing `v7cp05/` and the three artifact zips. Extract new canonical tar.zst into `v7cp05/`. All required raw price hashes are recorded in CANONICAL_MANIFEST.json. Example:

```sh
unzip RIZAN_V7_CP05_EVIDENCE_20261205.zip
mkdir -p v7runtime v7physical v7legacy
unzip -q V7_RUNTIME.zip -d v7runtime
unzip -q CP33_PHYSICAL_RUNTIME.zip -d v7physical
unzip -q V7_LEGACY_SOURCE.zip -d v7legacy
chmod +x v7runtime/NovemberReplay v7physical/NovemberReplay
# If artifact contains a SHA256SUMS manifest, verify from its root.
(cd v7runtime && sha256sum -c SHA256SUMS)
(cd v7physical && sha256sum -c SHA256SUMS)
(cd v7legacy && sha256sum -c SHA256SUMS)
tar --zstd -xf RIZAN_V7_CP05_CANONICAL_RESTORED_20261205.tar.zst -C v7cp05
cd v7cp05
python verify_canonical.py
python derive_phase.py
OPENBLAS_NUM_THREADS=1 python cp05_affordability_proxy.py
OPENBLAS_NUM_THREADS=1 python audit_physical_prefix.py
python reproduce_setup.py
# Preserve existing evidence before rerunning (otherwise native paths overwrite).
mv runs archived_runs
mv cp05_results.json archived_cp05_results.json
bash run_prefix.sh
bash run_full.sh
bash run_equity_handoff.sh
bash run_authority_prefix.sh 1
bash run_authority_prefix.sh 2
bash run_financial_prefix.sh
python audit_results.py
python audit_financial_prefix.py
python audit_attribution.py
```

The historical family universe is not prospective. Physical source-prefix cutoff 2015-01-01 is a test of candidate generation/tape selection, not proof of independent OOS. Monte Carlo uses 4,000 sampled-equity moving-block paths per block length 12,24,48,96; seed 20261204+block+cost*1000; reports maximum P95 across the four blocks. This is not full market-path MC. Never promote these results to LIVE. Runtime SHA-256s: V7 b466bd9769205f069b058235a9bcb4d29e0b762e0ca20398a1baa67154e8d99e; physical Phase A d3fb9fff95669bf2f5747bb98594bd52fdfb486c28a1099da0525bc8c7f933ec; legacy source 4c8b93e801894bc256a8b0d2cc0a77cb9c5f01c6a5f1262e9b2e7591f8976fe5. Source repository artifact IDs 15847927964, 15672393268, 15700658955 respectively.

## Next experiment

Keep V4 and STATIC08 as direct parent/donor. Do not repeat the paired-stop challenger or D1 full deadlock. Audit actual requested/admitted seed risk at each capital milestone and signal-family exposure, especially stress min-volume denials and 2017–2018 loss clusters. Integrate actual-equity feasible candidate ranking and concurrent lifecycle arbitration into the native C# host (existing CP61 reference is not sufficient). Preserve global high-water mark and hard margin/risk rules. Require risk state, incumbent available margin, and settled/strictly matured evidence at every admission. Implement reversible allocation and opportunity selection rather than another one-way handoff; evaluate on exact canonical inputs and paired 1x/2x native replay, then block/regime MC, physical financial prefix, perturbation and broker limits. Do not reset drawdown peak to bypass the 45% freeze. No target result fabricated or mathematically stitched.
