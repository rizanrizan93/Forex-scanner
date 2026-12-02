#!/usr/bin/env bash
# CP33B physical Seed diagnostics. Research only; no future BTC rows.
set -euo pipefail
root=${RIZAN_RESEARCH_ROOT:-$(pwd)};cd "$root"
arm=${1:?VERIFY or CONTROL/SEED04/SEED025};cost=${2:-1}
train="$root/seed_train_2012_2018"
printf '%s  %s\n' \
 2f253e709abc6d3f520d73836fbb91817f4a7de673ec038d150cdd6244a021a9 "$train/xau_2012_2026.csv" \
 550c784a3365e2179bb046da66a1e7f285212fe663d2e6e0cbce232921171ed5 "$train/eur_2012_2026.csv" \
 d38894f807cbf061b74455a38e9dfaad77fb1a84c4e351705ab26277be8b0ee3 "$train/BTCUSD_M1.csv" \
 181acbb3bc6efefc7eb108c0c0243dfb5f76b8ebce8ad8cab289b0846e0de367 "$train/seed/base10512_symbol0.bin" \
 1abb25ffb52a8ee5bc16833c22bc192590d9bddbcd98522865f42d5c66241297 "$train/seed/base10512_symbol1.bin" \
 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 "$train/seed/gate_D1_756.txt" \
 9d0cbf121156360cf1ec84b384b0cedd1b462cbf0be0e4f438eef5e5e0ef14f2 "$train/profile.json" \
 37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570 "$root/macro_off.json" | sha256sum -c -
(cd runtime_seed_prefix && sha256sum -c SHA256SUMS >/dev/null)
if [[ "$arm" == VERIFY ]]; then echo SEED_PREFIX_INPUT_AND_RUNTIME_MANIFESTS_PASS;exit 0;fi
case "$arm" in CONTROL|SEED04|SEED025) ;; *) echo UNREGISTERED_ARM;exit 2;; esac
[[ "$cost" == 1 || "$cost" == 2 ]]
# Fail closed unless preregistered full controls are terminal and hash-identical.
for item in V4_B1:cd811f1eb142e6afdefad23b64df867cc5489a88a8df618a90aae9e79f0e6135 V4_B2:98bd8509676efffa374c3658c5513abe6aa4a343c06919251431c8f16543088b CP17_B1:e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca CP17_B2:33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff V5_OFF_B1:cd811f1eb142e6afdefad23b64df867cc5489a88a8df618a90aae9e79f0e6135 V5_OFF_B2:98bd8509676efffa374c3658c5513abe6aa4a343c06919251431c8f16543088b; do
  name=${item%%:*}; hash=${item#*:}; n=${name: -1}; d="$root/runs/CP33_CONTROL_$name"
  [[ $(cat "$d/exit_code") == 0 ]]
  printf '%s  %s\n' "$hash" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
done
# Independent telemetry/index parity is also a prerequisite before risk experiments.
for name in TRACE_B1 TRACE_B2 INDEX_B1 INDEX_B2; do
 n=${name: -1}; d="$root/runs/CP33_DIAGNOSTIC_$name"; [[ $(cat "$d/exit_code") == 0 ]]
 if [[ $n == 1 ]]; then hash=e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca; else hash=33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff; fi
 printf '%s  %s\n' "$hash" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
done
# Require both physical CONTROL receipts with verified economic prefix parity.
if [[ "$arm" != CONTROL ]]; then
 python - <<'PYCHECK'
import cp33_seed_train_audit as a,json
for cost in (1,2):
 d=a.ROOT/'seed_train_2012_2018'/'runs'/f'CONTROL_B{cost}'
 p=d/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
 r=a.ROOT/f'runs/CP33_CONTROL_CP17_B{cost}/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
 j=json.loads((d/'seed_train_audit.json').read_text());assert j['arm']=='CONTROL' and j['cost']==cost and j['receipt_sha256']==a.sha(p) and a.sha(r)==a.PIN[cost]
 assert a.check_control(a.read(r),a.read(p))==j['control_prefix_exact_counts']
PYCHECK
fi
for v in ${!RESEARCH_@}; do unset "$v"; done
unset BTC_SIGNAL_CACHE
export BTC_FRIDAY_CLOSE_UTC_HOUR=22 BTC_INPUT="$train/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$train/profile.json" SEED_DATA="$train/seed"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xC0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40 RESEARCH_CP33_FACTOR="$arm" RESEARCH_CP33_EMPTY_BTC_PREFIX=1
mkdir -p "$train/runs";out="$train/runs/${arm}_B$cost";mkdir "$out"
set +e
"$root/runtime_seed_prefix/NovemberReplay" "$train/xau_2012_2026.csv" "$train/eur_2012_2026.csv" "$out/receipt.json" research 2012 2018 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]};set -e;printf '%s\n' "$code" > "$out/exit_code";[[ "$code" == 0 ]]
python cp33_seed_train_audit.py "$arm" "$cost" | tee "$out/audit.log"
