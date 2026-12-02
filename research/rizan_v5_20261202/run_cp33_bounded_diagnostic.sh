#!/usr/bin/env bash
# Isolated exact 2020 CP18 control; not full parity or a financial ablation.
set -euo pipefail
cd "${RIZAN_RESEARCH_ROOT:-$(pwd)}";root=$PWD;arm=${1:?INDEX_B2/TRACE_B2/INDEX_B1/TRACE_B1};cost=${arm: -1}
case "$arm" in INDEX_B1|INDEX_B2) runtime=runtime_indexed;; TRACE_B1|TRACE_B2) runtime=runtime_telemetry;; *) exit 2;; esac
train="$root/growth_train_2020"
printf '%s  %s\n' bb95e0e950a7e04c3a1680de28335e2a55a3b8239dfc13bcb9e53afdca0533b7 "$train/xau_2012_2026.csv" 83ae369c601a5828b8c61f4ce6c3b963e61aa9ccc467001d2ccec2aeafa85581 "$train/eur_2012_2026.csv" 7721c3ba7bf628ace7cb475bd34d33e7fe989a636922a1827cb4c11884678c84 "$train/BTCUSD_M1.csv" 86254cba0549eabdf7f9e69070ec48a2a7640898845b92d110914782478e9ff5 "$train/profile.json" 37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570 "$root/macro_off.json" | sha256sum -c -
(cd "$runtime" && sha256sum -c SHA256SUMS >/dev/null)
if pgrep -f '^/mnt/data/cp33/runtime_(indexed|telemetry)/NovemberReplay' >/dev/null; then echo 'OTHER_DIAGNOSTIC_ACTIVE';exit 3;fi
anon=$(awk '$1=="anon"{print $2}' /sys/fs/cgroup/memory.stat);[[ "$anon" -lt 2600000000 ]] || { echo 'MEMORY_HEADROOM_INSUFFICIENT';exit 3; }
for v in ${!RESEARCH_@}; do unset "$v"; done
unset BTC_SIGNAL_CACHE SEED_DATA
export BTC_INPUT="$train/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$train/profile.json"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0x30000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=1
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40 RESEARCH_V5_DIAG_INITIAL=1000000
if [[ "$arm" == TRACE_* ]]; then export RESEARCH_CP33_TELEMETRY=1;fi
mkdir -p "$train/diagnostic";out="$train/diagnostic/$arm";mkdir "$out"
set +e
"$root/$runtime/NovemberReplay" "$train/xau_2012_2026.csv" "$train/eur_2012_2026.csv" "$out/receipt.json" research 2020 2020 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]};set -e;printf '%s\n' "$code" > "$out/exit_code";[[ "$code" == 0 ]]
p="$out/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$cost.json.gz";test -s "$p";sha256sum "$p" | tee "$out/actual_receipt.sha256"
if [[ "$cost" == 1 ]];then h=9c71799579a926bca56410cf59fb1c372f798a9c9300874d33cabe63fb7868e9;else h=41cae10d0eaf404a378c809ec3f8113e5e8bf5aa38e3f3b15a115c307ccf80a1;fi
printf '%s  %s\n' "$h" "$p" | sha256sum -c - | tee "$out/parity.log"
