#!/usr/bin/env bash
# V4R02 isolated volatility track; mandatory paired CONTROL byte parity.
set -euo pipefail
cd "${RIZAN_RESEARCH_ROOT:-$(pwd)}";root=$PWD;arm=${1:?CONTROL/VOL_HALF/VOL_FULL};cost=${2:?1 or 2}
case "$arm" in CONTROL|VOL_HALF|VOL_FULL) ;; *) exit 2;; esac
[[ $cost == 1 || $cost == 2 ]]
train="$root/growth_train_2020";out="$train/v4r02/${arm}_B$cost"
printf '%s  %s\n' bb95e0e950a7e04c3a1680de28335e2a55a3b8239dfc13bcb9e53afdca0533b7 "$train/xau_2012_2026.csv" 83ae369c601a5828b8c61f4ce6c3b963e61aa9ccc467001d2ccec2aeafa85581 "$train/eur_2012_2026.csv" 7721c3ba7bf628ace7cb475bd34d33e7fe989a636922a1827cb4c11884678c84 "$train/BTCUSD_M1.csv" 86254cba0549eabdf7f9e69070ec48a2a7640898845b92d110914782478e9ff5 "$train/profile.json" 37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570 "$root/macro_off.json" | sha256sum -c -
(cd runtime_v4r02 && sha256sum -c SHA256SUMS >/dev/null)
if [[ "$arm" != CONTROL ]]; then
 test -s "$train/v4r02_prefix/feature_prefix_audit.json"
 [[ $(cat "$root/v4r02_prefix.exit") == 0 ]]
 for n in 1 2; do
  d="$train/v4r02/CONTROL_B$n"; [[ $(cat "$d/exit_code") == 0 ]];test -s "$d/audit.json"
  if [[ $n == 1 ]];then h=1a176a9284d77920f7a08c93a8eaa5fa58be7b260d629941642e3d1ef5c2e511;else h=6cfe95380e285b0a567079ae40628c6acb849f15d747c9ae834e724dd7cdbf66;fi
  printf '%s  %s\n' "$h" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
 done
fi
if pgrep -f '^/mnt/data/cp33/runtime_v4r02/NovemberReplay' >/dev/null; then echo 'OTHER_V4_ACTIVE';exit 3;fi
anon=$(awk '$1=="anon"{print $2}' /sys/fs/cgroup/memory.stat);[[ "$anon" -lt 2600000000 ]] || { echo 'MEMORY_HEADROOM_INSUFFICIENT';exit 3; }
for v in ${!RESEARCH_@}; do unset "$v"; done
unset BTC_SIGNAL_CACHE SEED_DATA
export BTC_INPUT="$train/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$train/profile.json"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0x40000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=1
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_DIAG_INITIAL=1000000 RESEARCH_ADMISSION_DD_GUARD=0 RESEARCH_V4R_VOLATILITY="$arm"
mkdir -p "$train/v4r02";mkdir "$out"
set +e
"$root/runtime_v4r02/NovemberReplay" "$train/xau_2012_2026.csv" "$train/eur_2012_2026.csv" "$out/receipt.json" research 2020 2020 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]};set -e;printf '%s\n' "$code" > "$out/exit_code";[[ "$code" == 0 ]]
p="$out/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$cost.json.gz";test -s "$p";sha256sum "$p" | tee "$out/actual_receipt.sha256"
python v4r02_audit.py "$arm" "$cost" | tee "$out/audit.log"
