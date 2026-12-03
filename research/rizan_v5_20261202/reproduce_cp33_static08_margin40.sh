#!/usr/bin/env bash
# Reproduction of the bounded interaction and parity test. The archived executed runner is retained in evidence.
set -euo pipefail
cd "${RIZAN_RESEARCH_ROOT:-$(pwd)}";root=$PWD;year=${1:?2020/2021/2022};cost=${2:?1/2};mode=${3:-interaction}
[[ $cost == 1 || $cost == 2 ]]
case "$year" in
2020) train="$root/growth_train_2020";x=bb95e0e950a7e04c3a1680de28335e2a55a3b8239dfc13bcb9e53afdca0533b7;e=83ae369c601a5828b8c61f4ce6c3b963e61aa9ccc467001d2ccec2aeafa85581;b=7721c3ba7bf628ace7cb475bd34d33e7fe989a636922a1827cb4c11884678c84;p=86254cba0549eabdf7f9e69070ec48a2a7640898845b92d110914782478e9ff5;base="$train/dynamic_runs";h1=980ad0e4f3379a43a90bf8d49d7f623af5233011fd20d9c5418464718f4b4eaa;h2=6951f03f687a35a497493574c01cf556b4502126a7a5012be2f24a435099e9c7;;
2021) train="$root/growth_temporal_2021";x=5d4904d01157f3e002fb201f277a5cf7351bab825262a6781094719341930735;e=93e766d1bb5d18929eb793f3a8af85c6c5df6563403acb421dabcec199380826;b=c6f8eed8dd0f9ad1b7d8f6cbbdd7a1fddd3d66f283d1f93ecb77179702e8948c;p=98cfaee1d024020c2eb12c0754f25fdbd0f8533023d0adfc10a08bb48ca86a89;base="$train/runs";h1=3e27d2d50d9df73d957d0c485a0703c8becb58f93fda75acfe13b40b32124bde;h2=d134ec4b8d54260664b08df007274732b7614408b8ec2e2c350f610d1f86d0b1;;
2022) train="$root/growth_temporal_2022";x=3544c84e11607fc46cb4381759c12734daf3e6d3925b4e7521f5b0f55767b5c3;e=8ddebfc163d3159079cea94e76c9325571763703000840ef8659ecc78ba35a9e;b=d5de9365a896baabf27b3a7c982092d0ab8a16b1855fef530cc82ec398969141;p=6e73c583ce4f9470f76dc9a17584a23f6239a2674a7d4e1e8b6c60b756e2ea46;base="$train/runs";h1=0230b9583420f60413d743d2285e21d908adb910c22ac0fc1d9f60dbe5d82c8b;h2=b3d957672a1bd4448c7f709b68f3abddec9f557edd8a61611402ea59f33e737a;;
*) exit 2;;esac
printf '%s  %s\n' "$x" "$train/xau_2012_2026.csv" "$e" "$train/eur_2012_2026.csv" "$b" "$train/BTCUSD_M1.csv" "$p" "$train/profile.json" 37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570 "$root/macro_off.json" | sha256sum -c -
case "$mode" in
interaction) runtime=runtime_dynamic_symbol;out="$root/static08_margin40/$year/B$cost";;
parity) [[ $year == 2022 ]];runtime=runtime_full_static08_margin40;out="$root/static08_margin40_index_parity/$year/B$cost";;
*) exit 2;;esac
(cd "$runtime" && sha256sum -c SHA256SUMS >/dev/null)
for n in 1 2; do d="$base/STATIC08_B$n";[[ $(cat "$d/exit_code") == 0 ]];test -s "$d/audit.json";if [[ $n == 1 ]];then h=$h1;else h=$h2;fi;printf '%s  %s\n' "$h" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz"|sha256sum -c -;done
[[ $(cat "$root/temporal22_active_all.exit") == 0 ]]
for v in ${!RESEARCH_@};do unset "$v";done
unset BTC_SIGNAL_CACHE SEED_DATA
export BTC_INPUT="$train/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$train/profile.json"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0x80000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40 RESEARCH_V5_DIAG_INITIAL=1000000 RESEARCH_CP33_DYNAMIC_SYMBOL=STATIC08 RESEARCH_ENTRY_MARGIN=0.40
mkdir -p "$(dirname "$out")";mkdir "$out"
set +e
"$root/$runtime/NovemberReplay" "$train/xau_2012_2026.csv" "$train/eur_2012_2026.csv" "$out/receipt.json" research "$year" "$year" 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]};set -e;printf '%s\n' "$code" > "$out/exit_code";[[ "$code" == 0 ]]
if [[ $mode == interaction ]]; then
 python cp33_static08_margin40_audit.py "$year" "$cost" | tee "$out/audit.log"
else
 ref="$root/static08_margin40/$year/B$cost";[[ $(cat "$ref/exit_code") == 0 ]]
 case "$cost" in
 1) expected=d899988e01ae7b59c6c0bf223dc60c9907a5bff1a86bd21d3e2f662e660780c6;;
 2) expected=63b33c110e346f2424743616f87a7d5cf3775c5d1fd46d7095160840f791c4de;;
 esac
 f="INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$cost.json.gz"
 printf '%s  %s\n' "$expected" "$ref/$f" "$expected" "$out/$f" | sha256sum -c -
 cmp "$ref/$f" "$out/$f"
 python - "$ref" "$out" <<'EOF'
import json,sys,pathlib
p,q=map(pathlib.Path,sys.argv[1:]); a=json.loads((p/'receipt.json.v5_gate.json').read_text()); b=json.loads((q/'receipt.json.v5_gate.json').read_text()); assert a==b
(q/'parity.json').write_text(json.dumps({'raw_exact':True,'gate_exact':True,'prior':str(p)},indent=2)+'\n'); print('PASS exact raw + gate parity')
EOF
fi
