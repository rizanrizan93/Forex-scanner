#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"; root=$PWD; cost=${1:?1/2}; [[ $cost == 1 || $cost == 2 ]]; out="$root/cp12d/B$cost"; mkdir -p "$out"
for v in ${!RESEARCH_@};do unset "$v";done
unset BTC_SIGNAL_CACHE
export BTC_INPUT="$root/november_research/data/corrected/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$root/cp12d/profile.json" SEED_DATA="$root/cp12d/seed"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xA0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40
export RESEARCH_CP33_DYNAMIC_SYMBOL=STATIC08 RESEARCH_ENTRY_MARGIN=0.40 RESEARCH_CP37_FULL=STATIC08
set +e
"$root/fresh_runtime/NovemberReplay" "$root/november_research/data/corrected/xau_2012_2026.csv" "$root/november_research/data/corrected/eur_2012_2026.csv" "$out/receipt.json" research 2012 2026 > "$out/native.log" 2>&1
code=$?; set -e; echo "$code" > "$out/exit_code"; echo "CP12D B$cost exit=$code"; exit "$code"
