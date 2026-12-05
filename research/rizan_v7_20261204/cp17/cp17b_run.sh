#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"; root=$PWD; arm=${1:?CP56/CP52}; cost=${2:?1/2}; [[ $arm == CP56 || $arm == CP52 ]]; [[ $cost == 1 || $cost == 2 ]]
sha256sum -c CANONICAL_SHA256SUMS >/dev/null
out="$root/cp17runs/ADAPT_$arm/B$cost"; mkdir -p "$(dirname "$out")"; mkdir "$out"
for v in ${!RESEARCH_@};do unset "$v";done
unset BTC_SIGNAL_CACHE
export BTC_INPUT="$root/november_research/data/corrected/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$root/source15_adapt/profile.json" SEED_DATA="$root/source15_adapt/seed"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xA0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40
export RESEARCH_CP51_HYPER=1 RESEARCH_CP52_MODE=MARGIN_ONLY
runtime="$root/${arm,,}_runtime/NovemberReplay"
env | grep -E '^(RESEARCH_|DOTNET_|BTC_INPUT|MACRO_DATA|SEED_DATA)' | sort > "$out/env.txt"
cd "$out"
set +e
"$runtime" "$root/november_research/data/corrected/xau_2012_2026.csv" "$root/november_research/data/corrected/eur_2012_2026.csv" "$out/receipt.json" research 2012 2026 > "$out/native.log" 2>&1
code=$?; set -e; echo "$code" > "$out/exit_code"; [[ $code == 0 ]] || exit "$code"
python "$root/cp12a_audit.py" "$out" "$cost" > "$out/audit.log" 2>&1
