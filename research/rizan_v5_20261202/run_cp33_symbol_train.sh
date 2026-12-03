#!/usr/bin/env bash
# CP33B preregistered isolated 2020 symbol stress-cap diagnostics. No continuous-wallet claim.
set -euo pipefail
root=${RIZAN_RESEARCH_ROOT:-$(pwd)}; cd "$root"
arm=${1:?VERIFY or CONTROL/SYMBOL05/SYMBOL06/SYMBOL08}; cost=${2:-1}
train="$root/growth_train_2020"
printf '%s  %s\n' bb95e0e950a7e04c3a1680de28335e2a55a3b8239dfc13bcb9e53afdca0533b7 "$train/xau_2012_2026.csv" 83ae369c601a5828b8c61f4ce6c3b963e61aa9ccc467001d2ccec2aeafa85581 "$train/eur_2012_2026.csv" 7721c3ba7bf628ace7cb475bd34d33e7fe989a636922a1827cb4c11884678c84 "$train/BTCUSD_M1.csv" 86254cba0549eabdf7f9e69070ec48a2a7640898845b92d110914782478e9ff5 "$train/profile.json" | sha256sum -c -
printf '%s  %s\n' 37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570 "$root/macro_off.json" | sha256sum -c -
(cd runtime_symbol_factor && sha256sum -c SHA256SUMS >/dev/null)
if [[ "$arm" == VERIFY ]]; then echo TRAIN_INPUT_AND_RUNTIME_MANIFESTS_PASS;exit 0;fi
case "$arm" in CONTROL|SYMBOL05|SYMBOL06|SYMBOL08) ;; *) echo UNREGISTERED_ARM; exit 2;; esac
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
expected1=9c71799579a926bca56410cf59fb1c372f798a9c9300874d33cabe63fb7868e9
expected2=41cae10d0eaf404a378c809ec3f8113e5e8bf5aa38e3f3b15a115c307ccf80a1
# First-factor terminal decisions must be complete; do not bypass the locked order.
python - <<'PYCHECK'
import json,hashlib
from pathlib import Path
for name,base,arms,audit in [
 ('cp33_seed_paired_actual.json','seed_train_2012_2018/runs',('CONTROL','SEED04','SEED025'),'seed_train_audit.json'),
 ('cp33_preflight_paired_actual.json','growth_train_2020/runs',('CONTROL','PREFLIGHT_COST1','PREFLIGHT_BASE_ONLY'),'preflight_train_audit.json')]:
 j=json.loads(Path(name).read_text());rows=j['rows'];assert {(x['arm'],x['cost']) for x in rows}=={(a,c) for a in arms for c in (1,2)}
 for r in rows:
  d=Path(base)/f"{r['arm']}_B{r['cost']}"
  assert (d/'exit_code').read_text().strip()=='0'
  a=json.loads((d/audit).read_text());p=d/f"INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{r['cost']}.json.gz"
  assert a['receipt_sha256']==r['receipt_sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
PYCHECK
if [[ "$arm" != CONTROL ]]; then
 for n in 1 2; do
  d="$train/symbol_runs/CONTROL_B$n"; [[ $(cat "$d/exit_code") == 0 ]]; if [[ $n == 1 ]]; then hash=$expected1;else hash=$expected2;fi
  printf '%s  %s\n' "$hash" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
 done
fi
for v in ${!RESEARCH_@}; do unset "$v"; done
unset BTC_SIGNAL_CACHE SEED_DATA
export BTC_INPUT="$train/BTCUSD_M1.csv" MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$train/profile.json"
export RESEARCH_PATH=B RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xC0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_FILL_GATE=1 RESEARCH_V5_SEED_SIZING=1 RESEARCH_V5_SEED_CAP=0.06 RESEARCH_V5_GROWTH_ENVELOPE=1 RESEARCH_V5_GROWTH_PROFILE=UNCAPPED40 RESEARCH_V5_DIAG_INITIAL=1000000 RESEARCH_CP33_SYMBOL_FACTOR="$arm"
mkdir -p "$train/symbol_runs";out="$train/symbol_runs/${arm}_B$cost";mkdir "$out"
set +e
"$root/runtime_symbol_factor/NovemberReplay" "$train/xau_2012_2026.csv" "$train/eur_2012_2026.csv" "$out/receipt.json" research 2020 2020 2>&1 | tee "$out/native.log"
code=${PIPESTATUS[0]};set -e;printf '%s\n' "$code" > "$out/exit_code";[[ "$code" == 0 ]]
receipt="$out/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$cost.json.gz";test -s "$receipt";sha256sum "$receipt" | tee "$out/actual_receipt.sha256"
if [[ "$arm" == CONTROL ]]; then if [[ $cost == 1 ]];then hash=$expected1;else hash=$expected2;fi;printf '%s  %s\n' "$hash" "$receipt" | sha256sum -c - | tee "$out/parity.log";fi
