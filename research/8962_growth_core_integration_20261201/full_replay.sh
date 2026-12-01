#!/usr/bin/env bash
# Foreground runner. Execute on durable Linux x86_64 storage; no LIVE integration.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
root=$PWD
verify(){ printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
verify defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7 inputs/xau_2012_2026.csv
verify 710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5 inputs/eur_2012_2026.csv
verify 9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51 inputs/BTCUSD_M1.csv
verify aeebd5957421efca21d3f6bb7feef75bc7568193cab272657aab319339be664a runtime/offline-buffer-build/NovemberReplay.dll
verify ac27519ab24e19c303c2c7ffd17a1e66de310852e83e1d7e292d120ab9c00a0f challengers/early_normal/profile.json
verify 4afa823b6d468025bb4354d77a42956f45cafc4491067580b6762e5c2f389688 challengers/early_normal/seed/base10512_symbol0.bin
verify a4841e5758b729962539dd466b0ead9af6c9761f7fb160834496e536f16997ac challengers/early_normal/seed/base10512_symbol1.bin
verify 2a98eb2f6e5adb00a2e7e292838b66afbe9a9abeefcea7a4e18b13e35ae74156 challengers/early_normal/seed/gate_D1_756.txt
verify be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e runs/fresh_xau_tape.json
verify a3ac1d202d1c881c0ae96423ef4cd3c089d54816a1e9b6b61cfcb21f959846d7 runs/fresh_eur_tape.json
if [[ ${1:-} == --verify-only ]]; then echo 'PREFLIGHT_PASS: no replay started'; exit 0; fi
# Each attempt gets its own directory; prior results never overwritten.
run=$(mktemp -d "$root/runs/full_B1_XXXXXXXX")
exec 9>"$root/full_b1.lock"
flock -n 9 || { echo 'Another replay holds lock'; exit 1; }
printf '%s\n' "$run" > "$root/current_attempt.txt"
export BTC_INPUT="$root/inputs/BTCUSD_M1.csv" MACRO_DATA="$root/macro.json" RESEARCH_CONFIGS="$root/challengers/early_normal/profile.json" SEED_DATA="$root/challengers/early_normal/seed"
export RESEARCH_PATH=B RESEARCH_COST=1 DOTNET_GCHeapHardLimit=0xA0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
unset RESEARCH_NEXT_M1 BTC_SIGNAL_CACHE
printf '%s\n' "RUNNING $(date -u +%FT%TZ)" > "$run/status.txt"
set +e
"$root/runtime/offline-buffer-build/NovemberReplay" "$root/inputs/xau_2012_2026.csv" "$root/inputs/eur_2012_2026.csv" "$run/receipt.json" research 2012 2026 > "$run/native.log" 2>&1
rc=$?
set -e
printf '%s\n' "NATIVE_EXIT=$rc $(date -u +%FT%TZ)" >> "$run/status.txt"
if [[ $rc != 0 ]]; then exit "$rc"; fi
receipt="$run/INTEGRATE_early_normal_8962_B_cost1.json.gz"
python "$root/terminal_audit.py" "$receipt" --output "$run/TERMINAL_AUDIT.json" | tee "$run/audit.log"
printf '%s\n' "FULL_TERMINAL_VERIFIED $(date -u +%FT%TZ)" >> "$run/status.txt"
