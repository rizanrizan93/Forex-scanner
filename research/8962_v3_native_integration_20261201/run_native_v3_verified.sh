#!/usr/bin/env bash
# Foreground native replay, research only. Prepare exact input/profile/seed files
# according to EXACT_INPUT_RECOVERY_CHECKPOINT.json. No LIVE access.
set -euo pipefail
root="$(realpath "${1:?pass reconstructed research root}")"
case_id="${2:-B1_V3}"; cost="${3:-1}"; path="${4:-B}"
[[ "$path" == B || "$path" == A ]] || exit 2
[[ "$cost" == 1 || "$cost" == 2 ]] || exit 2
cd "$root"
mkdir -p "runs/$case_id"
verify(){ printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
verify defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7 native_inputs/xau_2012_2026.csv
verify 710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5 native_inputs/eur_2012_2026.csv
verify 9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51 native_inputs/BTCUSD_M1.csv
verify a423771dbf12cec790c864a9e41a66a7636388ec6eed79b09486ba28a4283748 profile/frozen_profile.json
verify 4afa823b6d468025bb4354d77a42956f45cafc4491067580b6762e5c2f389688 profile/seed/base10512_symbol0.bin
verify a4841e5758b729962539dd466b0ead9af6c9761f7fb160834496e536f16997ac profile/seed/base10512_symbol1.bin
verify 2a98eb2f6e5adb00a2e7e292838b66afbe9a9abeefcea7a4e18b13e35ae74156 profile/seed/gate_D1_756.txt
verify a3ac1d202d1c881c0ae96423ef4cd3c089d54816a1e9b6b61cfcb21f959846d7 runs/fresh_eur_tape.json
if [[ -e runs/fresh_xau_tape.json ]]; then verify be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e runs/fresh_xau_tape.json; fi
[[ ! -e "runs/$case_id/INCUMBENT_SHADOW_OVERLAY_FULL_${path}_cost${cost}.json.gz" ]] || { echo 'Existing terminal receipt; refusing overwrite';exit 2; }
(cd runtime_verified; sha256sum -c SHA256SUMS >/dev/null; ./NovemberReplay --v3-selftest)
export BTC_INPUT="$root/native_inputs/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$root/profile/frozen_profile.json" SEED_DATA="$root/profile/seed"
export RESEARCH_PATH="$path" RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xA0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=1
unset RESEARCH_GROWTH_BRAIN RESEARCH_GROWTH_BRAIN_RETENTION RESEARCH_CONTRACT_ROUTER RESEARCH_ADMISSION_DD_GUARD RESEARCH_MAX_POSITIONS RESEARCH_ENTRY_MARGIN RESEARCH_EXPERT_SCHEDULE RESEARCH_NEXT_M1 BTC_SIGNAL_CACHE
"$root/runtime_verified/NovemberReplay" "$root/native_inputs/xau_2012_2026.csv" "$root/native_inputs/eur_2012_2026.csv" "$root/runs/$case_id/receipt.json" research 2012 2026
verify be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e runs/fresh_xau_tape.json
