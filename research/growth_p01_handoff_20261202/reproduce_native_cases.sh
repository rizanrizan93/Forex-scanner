#!/usr/bin/env bash
# Reproduce isolated P0/P1 and startup native experiments.
# Frozen V4 checkpoint must be unpacked with verified price inputs.
set -euo pipefail
V="${RIZAN_RESEARCH_ROOT:?set to unpacked V4 checkpoint root}"
OUT="${RIZAN_OUTPUT_ROOT:?set to a NEW isolated output directory}"
MODE="${1:?START_SEED|START_GROWTH|START_BUF42|NO_BTC_COMPRESS|RESERVE_XAU|REDUCE_XAU}"
START="${2:?start year}"
END="${3:?end year}"
COST="${4:?1 or 2}"
[[ "$COST" == 1 || "$COST" == 2 ]]
[[ "$START" =~ ^20[0-9][0-9]$ && "$END" =~ ^20[0-9][0-9]$ && "$START" -le "$END" ]]
verify(){ printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
verify defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7 "$V/native_inputs/xau_2012_2026.csv"
verify 710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5 "$V/native_inputs/eur_2012_2026.csv"
verify 9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51 "$V/native_inputs/BTCUSD_M1.csv"
verify a423771dbf12cec790c864a9e41a66a7636388ec6eed79b09486ba28a4283748 "$V/profile/frozen_profile.json"
verify 4afa823b6d468025bb4354d77a42956f45cafc4491067580b6762e5c2f389688 "$V/profile/seed/base10512_symbol0.bin"
verify a4841e5758b729962539dd466b0ead9af6c9761f7fb160834496e536f16997ac "$V/profile/seed/base10512_symbol1.bin"
verify 2a98eb2f6e5adb00a2e7e292838b66afbe9a9abeefcea7a4e18b13e35ae74156 "$V/profile/seed/gate_D1_756.txt"
verify 43a50b45bbb0b31cc9af1674afb50765658cc845aef7bdd34fdda3f7b0f46dae "$V/RIZAN_V4_SPEED_RUNTIME.zip"
verify a3ac1d202d1c881c0ae96423ef4cd3c089d54816a1e9b6b61cfcb21f959846d7 "$V/runs/fresh_eur_tape.json"
verify be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e "$V/runs/fresh_xau_tape.json"
mkdir -p "$OUT/runs" "$OUT/runtime"
if [[ ! -f "$OUT/runtime/NovemberReplay" ]]; then unzip -q "$V/RIZAN_V4_SPEED_RUNTIME.zip" -d "$OUT/runtime"; fi
chmod +x "$OUT/runtime/NovemberReplay"
(cd "$OUT/runtime" && sha256sum -c SHA256SUMS)
cp "$V/runs/fresh_eur_tape.json" "$V/runs/fresh_xau_tape.json" "$OUT/runs/"
unset RESEARCH_GROWTH_BRAIN RESEARCH_GROWTH_BRAIN_RETENTION RESEARCH_CONTRACT_ROUTER RESEARCH_ADMISSION_DD_GUARD RESEARCH_MAX_POSITIONS RESEARCH_ENTRY_MARGIN RESEARCH_EXPERT_SCHEDULE RESEARCH_NEXT_M1 BTC_SIGNAL_CACHE RESEARCH_V5_MODE RESEARCH_V5_VARIANT
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
case "$MODE" in
 START_SEED) ID="START_${START}_${END}_B${COST}";;
 START_GROWTH) ID="START_GROWTH_${START}_${END}_B${COST}";;
 START_BUF42) ID="START_BUF42_${START}_${END}_B${COST}";export RESEARCH_ENTRY_MARGIN=.42;;
 NO_BTC_COMPRESS) ID="P0_NO_BTC_COMPRESS_${END}_B${COST}";unset RESEARCH_BTC_H4_COMPRESS32;;
 RESERVE_XAU|REDUCE_XAU) ID="P0_${MODE}_${END}_B${COST}";;
 *) echo invalid mode >&2;exit 2;;
esac
D="$OUT/runs/$ID";mkdir -p "$D";test ! -f "$D/${ID}_B_cost${COST}.json.gz"
python - "$V/profile/frozen_profile.json" "$D/profile.json" "$ID" "$MODE" "$START" "$END" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]));x=p[0];x.update(Id=sys.argv[3],Year=int(sys.argv[5]),EndYear=int(sys.argv[6]))
mode=sys.argv[4]
if mode in ('START_GROWTH','START_BUF42'):x['Seed']=None
if mode=='RESERVE_XAU':x.update(EurRisk=.60,BtcBatchRisk=.02)
if mode=='REDUCE_XAU':x.update(XauRisk=1.35)
json.dump(p,open(sys.argv[2],'w'),indent=2)
PY
export BTC_INPUT="$V/native_inputs/BTCUSD_M1.csv" MACRO_DATA="$V/macro_off.json" SEED_DATA="$V/profile/seed" RESEARCH_PATH=B RESEARCH_COST="$COST" RESEARCH_CONFIGS="$D/profile.json"
export DOTNET_GCHeapHardLimit=0xC0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
set +e
"$OUT/runtime/NovemberReplay" "$V/native_inputs/xau_2012_2026.csv" "$V/native_inputs/eur_2012_2026.csv" "$D/receipt.json" research "$START" "$END" >"$D/native.log" 2>&1
rc=$?
set -e
echo "$rc" >"$D/native.exit"
exit "$rc"
