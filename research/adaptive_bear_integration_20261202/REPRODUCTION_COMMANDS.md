# Native replay reproduction

Pinned source: Frozen V4 cf614945f66a515cdf964b294b068dad2a2ce08c, R3 e84da87549ddec0c4df5565d18823cd8519780fa, overlay build dc854f5bfdf8d929ab7f487349560ae197f7bdba (GitHub Actions run 46804593771, artifact 15567991749). Runtime artifacts V4 15477320101, R3 15560005853, overlay 15567991749.

## Canonical input SHA256
- XAU 5271503 rows: defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7
- EUR 5534545 rows: 710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5
- BTC 4137300 rows: 9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51
- V4 profile: a423771dbf12cec790c864a9e41a66a7636388ec6eed79b09486ba28a4283748

Actual switches (B1 adaptive $100 continuous shared wallet, 2012–2026):
```sh
export BTC_INPUT="$PWD/native_inputs/BTCUSD_M1.csv" MACRO_DATA="$PWD/macro_off.json" RESEARCH_CONFIGS="$PWD/profile/frozen_profile.json" SEED_DATA="$PWD/profile/seed" RESEARCH_PATH=B RESEARCH_COST=1 DOTNET_GCHeapHardLimit=0xC0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0 RESEARCH_BEAR_OVERLAY=adaptive RESEARCH_BEAR_DRAW_MULT=0.65 RESEARCH_BEAR_PERSIST_MULT=0.50 RESEARCH_BEAR_MIN_SAMPLES=30
unset RESEARCH_NATIVE_BEAR RESEARCH_BEAR_INITIAL RESEARCH_BEAR_ASSETS RESEARCH_ENTRY_MARGIN RESEARCH_GROWTH_BRAIN RESEARCH_GROWTH_BRAIN_RETENTION RESEARCH_CONTRACT_ROUTER RESEARCH_ADMISSION_DD_GUARD RESEARCH_MAX_POSITIONS RESEARCH_EXPERT_SCHEDULE RESEARCH_NEXT_M1 BTC_SIGNAL_CACHE
mkdir -p runs/fresh_adaptive_b1
./runtime_overlay/NovemberReplay "$PWD/native_inputs/xau_2012_2026.csv" "$PWD/native_inputs/eur_2012_2026.csv" "$PWD/runs/fresh_adaptive_b1/receipt.json" research 2012 2026
```
Control: exact V4 runtime, RESEARCH_BEAR_OVERLAY=off. Individual arms: drawdown or persistent, repeat cost 2. Do not run multiple instances concurrently in 4 GiB container; OOM observed. The 16 standalone cases are separate $5000 diagnostics, not extra deposits. P4 sample-equity MC is not execution-path MC. No live changes, no promotion or independent OOS certification. Local package carries exact profiles, raw native receipts, tapes and compiled runtime artifacts; private market feeds remain separate. Progress checkpoint is not serialized process state.
