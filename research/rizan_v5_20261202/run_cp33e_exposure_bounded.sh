#!/usr/bin/env bash
# CP33E bounded diagnostic runner; no full wallet or live deployment.
set -euo pipefail
cd "${RIZAN_RESEARCH_ROOT:-$(pwd)}";root=$PWD;year=${1:?2020/2021/2022};cost=${2:?1/2};mode=${3:?CONTROL/STATIC08/STATIC06_MARGIN40/STATIC07_MARGIN40/XAU_ONLY_ADAPTIVE_CAP_MARGIN40}
[[ $cost == 1 || $cost == 2 ]]
case "$year" in
2020) train="$root/growth_train_2020";x=bb95e0e950a7e04c3a1680de28335e2a55a3b8239dfc13bcb9e53afdca0533b7;e=83ae369c601a5828b8c61f4ce6c3b963e61aa9ccc467001d2ccec2aeafa85581;b=7721c3ba7bf628ace7cb475bd34d33e7fe989a636922a1827cb4c11884678c84;p=86254cba0549eabdf7f9e69070ec48a2a7640898845b92d110914782478e9ff5;base="$train/dynamic_runs";h1=980ad0e4f3379a43a90bf8d49d7f623af5233011fd20d9c5418464718f4b4eaa;h2=6951f03f687a35a497493574c01cf556b4502126a7a5012be2f24a435099e9c7;;
2021) train="$root/growth_temporal_2021";x=5d4904d01157f3e002fb201f277a5cf7351bab825262a6781094719341930735;e=93e766d1bb5d18929eb793f3a8af85c6c5df6563403acb421dabcec199380826;b=c6f8eed8dd0f9ad1b7d8f6cbbdd7a1fddd3d66f283d1f93ecb77179702e8948c;p=98cfaee1d024020c2eb12c0754f25fdbd0f8533023d0adfc10a08bb48ca86a89;base="$train/runs";h1=3e27d2d50d9df73d957d0c485a0703c8becb58f93fda75acfe13b40b32124bde;h2=d134ec4b8d54260664b08df007274732b7614408b8ec2e2c350f610d1f86d0b1;;
2022) train="$root/growth_temporal_2022";x=3544c84e11607fc46cb4381759c12734daf3e6d3925b4e7521f5b0f55767b5c3;e=8ddebfc163d3159079cea94e76c9325571763703000840ef8659ecc78ba35a9e;b=d5de9365a896baabf27b3a7c982092d0ab8a16b1855fef530cc82ec398969141;p=6e73c583ce4f9470f76dc9a17584a23f6239a2674a7d4e1e8b6c60b756e2ea46;base="$train/runs";h1=0230b9583420f60413d743d2285e21d908adb910c22ac0fc1d9f60dbe5d82c8b;h2=b3d957672a1bd4448c7f709b68f3abddec9f557edd8a61611402ea59f33e737a;;
*) exit 2;;esac
printf '%s  %s\n' "$x" "$train/xau_2012_2026.csv" "$e" "$train/eur_2012_2026.csv" "$b" "$train/BTCUSD_M1.csv" "$p" "$train/profile.json" 37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570 "$root/macro_off.json" | sha256sum -c -
runtime="$root/runtime_cp33e"
out="$root/cp33e_runs/$year/${mode}_B$cost"
(cd "$runtime" && sha256sum -c SHA256SUMS >/dev/null)
case "$mode" in
CONTROL|STATIC08) ;;
STATIC06_MARGIN40|STATIC07_MARGIN40|XAU_ONLY_ADAPTIVE_CAP_MARGIN40)
 for arm in CONTROL STATIC08;do
  for n in 1 2;do
   d="$root/cp33e_runs/$year/${arm}_B$n"
   [[ "$(cat "$d/exit_code")" == 0 && "$(cat "$d/parity.ok")" == PASS ]]
   (cd "$d" && sha256sum -c parity.sha256 >/dev/null)
  done
 done;;
*) exit 2;; esac
# New directories only; preserve all evidence on failure.
for v in ${!RESEARCH_@};do unset "$v";done
unset BTC_SIGNAL_CACHE SEED_DATA
export BTC_INPUT="$train/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$train/profile.json"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0x80000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40 RESEARCH_V5_DIAG_INITIAL=1000000 RESEARCH_CP33_DYNAMIC_SYMBOL="$mode"
if [[ $mode != CONTROL ]];then export RESEARCH_ENTRY_MARGIN=0.40;fi
mkdir -p "$(dirname "$out")";mkdir "$out"
set +e
"$runtime/NovemberReplay" "$train/xau_2012_2026.csv" "$train/eur_2012_2026.csv" "$out/receipt.json" research "$year" "$year" 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]};set -e;printf '%s\n' "$code" > "$out/exit_code";[[ "$code" == 0 ]]
f="INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$cost.json.gz"
test -s "$out/$f";test -s "$out/receipt.json.v5_gate.json"
if [[ $mode == CONTROL || $mode == STATIC08 ]];then
 case "$year:$cost:$mode" in
2020:1:CONTROL) expected=9c71799579a926bca56410cf59fb1c372f798a9c9300874d33cabe63fb7868e9;;
2020:2:CONTROL) expected=41cae10d0eaf404a378c809ec3f8113e5e8bf5aa38e3f3b15a115c307ccf80a1;;
2021:1:CONTROL) expected=a7367ec4a77878e8f4caa8462bb931f9ab1fa6b16a5d3af8a1849d655c59d95e;;
2021:2:CONTROL) expected=bb54f3766c5886ac950449a87b14fdcb29b3bbc0e7b6acd9312340aa82035d7a;;
2022:1:CONTROL) expected=dfb60c36e51f49dfb8fa762026abe2eafcd8567ca6cc1d79dbb08ab6b30fa413;;
2022:2:CONTROL) expected=2944ae77be471047e994f1246ad858a7dbdf8e915dfcf31ddd1e38974c1831ab;;
2020:1:STATIC08) expected=1d2d030789cbe350fbbcffb38d2e2b393e82e4c6f9bdc85f60102b7a4db1be79;;
2020:2:STATIC08) expected=71f3c716a79e7c08936b2f3e005d47aa86f1c4e94a0b2a2ce8eb1a7dd30dde72;;
2021:1:STATIC08) expected=c9efc690f8ba6f80fbfb581bb4fd4757b8a159027ddca4883202618bfe61f9a3;;
2021:2:STATIC08) expected=74a97877be2a64b2e1299a93873db01ceb8a2df73d12b614bb3b05d0a6d18f53;;
2022:1:STATIC08) expected=d899988e01ae7b59c6c0bf223dc60c9907a5bff1a86bd21d3e2f662e660780c6;;
2022:2:STATIC08) expected=63b33c110e346f2424743616f87a7d5cf3775c5d1fd46d7095160840f791c4de;;
*) exit 2;;esac
 if [[ $mode == CONTROL ]];then ref="$base/CONTROL_B$cost";else ref="$root/static08_margin40/$year/B$cost";fi
 printf '%s  %s\n' "$expected" "$ref/$f" "$expected" "$out/$f"|sha256sum -c -
 cmp "$ref/$f" "$out/$f"
 python - "$ref" "$out" <<'PY'
import json,sys,pathlib
p,q=map(pathlib.Path,sys.argv[1:])
assert json.loads((p/'receipt.json.v5_gate.json').read_text())==json.loads((q/'receipt.json.v5_gate.json').read_text()),"gate parity failure"
PY
 (cd "$out" && sha256sum "$f" receipt.json.v5_gate.json > parity.sha256)
 printf 'PASS\n' > "$out/parity.ok"
fi
(cd "$out" && sha256sum "$f" receipt.json receipt.json.v5_gate.json native.log exit_code > SHA256SUMS)
# Do not promote: financial ledger/DD/MC/frequency audit is a separate mandatory gate.
printf 'NATIVE_TERMINAL_PENDING_FINANCIAL_AUDIT\n'
