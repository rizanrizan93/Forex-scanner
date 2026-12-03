#!/usr/bin/env bash
# Independent portfolio envelope. Research only, no live changes.
set -euo pipefail
cd "${RIZAN_RESEARCH_ROOT:-$(pwd)}";root=$PWD;arm=${1:?CONTROL/PORTFOLIO06/PORTFOLIO08/PORTFOLIO09};cost=${2:?1 or 2}
case "$arm" in CONTROL|PORTFOLIO06|PORTFOLIO08|PORTFOLIO09) ;; *) exit 2;; esac
[[ $cost == 1 || $cost == 2 ]]
train="$root/growth_train_2020";out="$train/portfolio_runs/${arm}_B$cost"
printf '%s  %s\n' bb95e0e950a7e04c3a1680de28335e2a55a3b8239dfc13bcb9e53afdca0533b7 "$train/xau_2012_2026.csv" 83ae369c601a5828b8c61f4ce6c3b963e61aa9ccc467001d2ccec2aeafa85581 "$train/eur_2012_2026.csv" 7721c3ba7bf628ace7cb475bd34d33e7fe989a636922a1827cb4c11884678c84 "$train/BTCUSD_M1.csv" 86254cba0549eabdf7f9e69070ec48a2a7640898845b92d110914782478e9ff5 "$train/profile.json" 37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570 "$root/macro_off.json" | sha256sum -c -
(cd runtime_portfolio && sha256sum -c SHA256SUMS >/dev/null)
# All ten full archived receipts required, with prior factor terminal decisions pinned in preregistration.
for name in CONTROL_V4_B1 CONTROL_V4_B2 CONTROL_CP17_B1 CONTROL_CP17_B2 CONTROL_V5_OFF_B1 CONTROL_V5_OFF_B2 DIAGNOSTIC_INDEX_B1 DIAGNOSTIC_INDEX_B2 DIAGNOSTIC_TRACE_B1 DIAGNOSTIC_TRACE_B2; do
 n=${name: -1};d="$root/runs/CP33_$name";[[ $(cat "$d/exit_code") == 0 ]]
 case "$name" in CONTROL_V4_B1|CONTROL_V5_OFF_B1) h=cd811f1eb142e6afdefad23b64df867cc5489a88a8df618a90aae9e79f0e6135;; CONTROL_V4_B2|CONTROL_V5_OFF_B2) h=98bd8509676efffa374c3658c5513abe6aa4a343c06919251431c8f16543088b;; *_B1) h=e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca;; *_B2) h=33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff;; esac
 printf '%s  %s\n' "$h" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
done
if [[ "$arm" != CONTROL ]]; then
 for n in 1 2; do
  d="$train/portfolio_runs/CONTROL_B$n";[[ $(cat "$d/exit_code") == 0 ]];test -s "$d/audit.json"
  if [[ $n == 1 ]];then h=9c71799579a926bca56410cf59fb1c372f798a9c9300874d33cabe63fb7868e9;else h=41cae10d0eaf404a378c809ec3f8113e5e8bf5aa38e3f3b15a115c307ccf80a1;fi
  printf '%s  %s\n' "$h" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
 done
fi
for v in ${!RESEARCH_@}; do unset "$v";done
unset BTC_SIGNAL_CACHE SEED_DATA
export BTC_INPUT="$train/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$train/profile.json"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0x60000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40 RESEARCH_V5_DIAG_INITIAL=1000000 RESEARCH_CP33_PORTFOLIO_FACTOR="$arm"
mkdir -p "$train/portfolio_runs";mkdir "$out"
set +e
"$root/runtime_portfolio/NovemberReplay" "$train/xau_2012_2026.csv" "$train/eur_2012_2026.csv" "$out/receipt.json" research 2020 2020 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]};set -e;printf '%s\n' "$code" > "$out/exit_code";[[ "$code" == 0 ]]
python cp33_portfolio_train_audit.py "$arm" "$cost" | tee "$out/audit.log"
