#!/usr/bin/env bash
set -euo pipefail
cd "${RIZAN_RESEARCH_ROOT:-$(pwd)}"; root=$PWD; cost=${1:?1/2}; [[ $cost == 1 || $cost == 2 ]]
sha256sum -c CANONICAL_SHA256SUMS
(cd runtime_full_static08_margin40 && sha256sum -c SHA256SUMS >/dev/null)
for n in 1 2; do
 d="$root/static08_margin40_index_parity/2022/B$n"; [[ $(cat "$d/exit_code") == 0 ]]; test -s "$d/parity.json"
 case "$n" in 1) h=d899988e01ae7b59c6c0bf223dc60c9907a5bff1a86bd21d3e2f662e660780c6;; 2) h=63b33c110e346f2424743616f87a7d5cf3775c5d1fd46d7095160840f791c4de;; esac
 printf '%s  %s\n' "$h" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
 case "$n" in 1) h=e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca;; 2) h=33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff;; esac
 printf '%s  %s\n' "$h" "$root/CP17_B$n/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz"|sha256sum -c -
done
for v in ${!RESEARCH_@}; do unset "$v"; done
unset BTC_SIGNAL_CACHE
export BTC_INPUT="$root/native_inputs/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$root/profile/frozen_profile.json" SEED_DATA="$root/profile/seed"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xC0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40
export RESEARCH_CP33_DYNAMIC_SYMBOL=STATIC08 RESEARCH_ENTRY_MARGIN=0.40 RESEARCH_CP33_FULL_STATIC08_MARGIN40=1
mkdir -p "$root/full_static08_margin40"; out="$root/full_static08_margin40/B$cost"; mkdir "$out"
set +e
"$root/runtime_full_static08_margin40/NovemberReplay" "$root/native_inputs/xau_2012_2026.csv" "$root/native_inputs/eur_2012_2026.csv" "$out/receipt.json" research 2012 2026 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]}; set -e; printf '%s\n' "$code" > "$out/exit_code"; [[ "$code" == 0 ]]
python cp33_full_static08_reference_audit.py "$cost" | tee "$out/audit.log"
