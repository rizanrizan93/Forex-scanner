#!/usr/bin/env bash
set -euo pipefail
root=${RIZAN_RESEARCH_ROOT:-$(pwd)}
cd "$root"
case_id=${1:?Use V4_B1, V4_B2, CP17_B1, CP17_B2, V5_OFF_B1, V5_OFF_B2, or VERIFY}
sha256sum -c CANONICAL_SHA256SUMS
case "$case_id" in
 VERIFY) for r in runtime_v4 runtime_v5; do (cd "$r" && sha256sum -c SHA256SUMS >/dev/null); done; echo 'INPUT_AND_RUNTIME_MANIFESTS_PASS'; exit 0;;
 V4_B1) runtime=runtime_v4;cost=1;expected=cd811f1eb142e6afdefad23b64df867cc5489a88a8df618a90aae9e79f0e6135;;
 V4_B2) runtime=runtime_v4;cost=2;expected=98bd8509676efffa374c3658c5513abe6aa4a343c06919251431c8f16543088b;;
 CP17_B1) runtime=runtime_v5;cost=1;expected=e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca;;
 CP17_B2) runtime=runtime_v5;cost=2;expected=33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff;;
 V5_OFF_B1) runtime=runtime_v5;cost=1;expected=cd811f1eb142e6afdefad23b64df867cc5489a88a8df618a90aae9e79f0e6135;;
 V5_OFF_B2) runtime=runtime_v5;cost=2;expected=98bd8509676efffa374c3658c5513abe6aa4a343c06919251431c8f16543088b;;
 *) echo 'Unregistered case';exit 2;;
esac
(cd "$runtime" && sha256sum -c SHA256SUMS >/dev/null)
# Do not inherit experimental research settings from the calling shell.
for v in ${!RESEARCH_@}; do unset "$v"; done
unset BTC_SIGNAL_CACHE
export BTC_INPUT="$root/native_inputs/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$root/profile/frozen_profile.json" SEED_DATA="$root/profile/seed"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xC0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
if [[ "$case_id" == CP17_* ]]; then
 export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40
fi
out="$root/runs/CP33_CONTROL_${case_id}"
mkdir "$out" # Fail rather than overwrite existing evidence.
set +e
"$root/$runtime/NovemberReplay" "$root/native_inputs/xau_2012_2026.csv" "$root/native_inputs/eur_2012_2026.csv" "$out/receipt.json" research 2012 2026 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]}
set -e
printf '%s\n' "$code" > "$out/exit_code"
if [[ "$code" != 0 ]]; then exit "$code"; fi
receipt="$out/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost${cost}.json.gz"
test -s "$receipt"
sha256sum "$receipt" | tee "$out/actual_receipt.sha256"
printf '%s  %s\n' "$expected" "$receipt" | sha256sum -c - | tee "$out/parity.log"
