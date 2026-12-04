# CP07 capital productivity — research only
Parent CP06 terminal `6be0210696a06a37fa4723de43f981d548d05638`. Branch `research/rizan-v7-v4-evolution-20261204`. Preserve production.

Rehydrate CP05 canonical inputs and CP06 evidence per their REPRODUCE.md; extract CP07 archive into same scratch directory. `v7cp05/canonical/` must match exact canonical SHA256 manifest. CP07 uses `v7cp06/fullseed` for the early-handoff arms and regenerates extended seed tape `v7cp07/seed` using seven CP05 existing extra formulas with matured CP06 family-risk logic. The eight legacy family tapes remain retrospectively selected and end 2018. Bitcoin input begins 2019; no pre-2019 BTC data used. All actual native replays use one $100 wallet, leverage 200, path B, cost 1x or 2x, canonical cutoff 2026-11-13 03:00 UTC, existing V5 authority and CP06 shared headroom. No real trade.

Extract runtime archives into sibling dirs `v7cp07fallback`, `v7cp07trail`, `v7cp07smooth`, `v7cp07rotation` respectively. Verify zip digests below and `SHA256SUMS` within each extracted runtime. chmod +x NovemberReplay. Existing `v7cp06headroom` is the CP06 runtime. Preserve old output folders before replay; each script expects empty output folders or may overwrite its own receipts. Keep only one native process resident; initial price load can exceed lower .NET GC limits. The successful later executions use `DOTNET_GCHeapHardLimit=0xC0000000`. No price bytes are committed to GitHub.

```
cd v7cp07
OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python extend_seed.py
OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python prefix_2023.py
bash run_early.sh 1
bash run_fallback.sh 1
bash run_fallback.sh 2
bash run_trail.sh 1
bash run_trail.sh 2
bash run_smooth.sh 1
bash run_smooth.sh 2
bash run_rotation.sh 1
bash run_rotation.sh 2
bash run_early2500.sh 2
OPENBLAS_NUM_THREADS=1 python audit_cp07.py
python profit_giveback_audit.py
```

Native receipts are authoritative. Do not count failed / nonterminal runs. Multi-profile `run_early.sh` writes only last profile's `.v5_gate.json`; use per-profile gz receipt for finance, don't attribute that sidecar to first profile. CP07 fallback is sequential idle allocation, not concurrent seed/growth. No ownership bypass. Trail is a tighten-only policy based on observed quotes, no future values. Smooth headroom only activates at equity>=1000; uses at most .20 of existing loss headroom per order, never enlarges approved size. Rotation uses settled, strictly matured growth basket P&L by symbol; no cap above STATIC08. Stress remains sampled equity moving-block MC, not market path or broker certification. Historical reused-window results are not independent OOS.

Runtime artifact refs:
- fallback: build 0ae8cc6ede9de62601372b63c563c67b772177c9; workflow 47410467010; artifact 15881881658; SHA256 61447f74629053db6ec5120f9f3942dbcea0976d33f9deb4ea5906c364f53d27
- trail: build 863a22f41b46798bdbe3e863971a840c8ddf2141; workflow 47410929199; artifact 15881569074; SHA256 c2ce2040e7ee00a972dc959f57027261c6b63ab7cd479d2f71906f0cefe0407a
- smooth: build ce89dec6d9f2de85fa6b7c851b0fec80454e4f66; workflow 47411890191; artifact 15881068187; SHA256 cd7c452628c6c64338908c5b86f3f33bef25fbc9656adf5aa74490997fe3d1c4
- rotation: build d442f3a21a33f822854a64987521e469235d9994; workflow 47412360345; artifact 15882756592; SHA256 cb74801b503bb40c34085d51c279ff753822f723e99cef25badf4b499197151a
