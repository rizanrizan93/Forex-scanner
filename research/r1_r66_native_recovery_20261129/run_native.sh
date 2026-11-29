#!/bin/bash
set -euo pipefail
cd /mnt/data/r66
out="$1"; cost="$2"; path="$3"; start="${4:-2019}"; seed="${5:-/mnt/data/r66/native_seed}"
export SEED_DATA="$seed" BTC_INPUT="$PWD/native_inputs/BTCUSD_M1.csv" MACRO_DATA="$PWD/macro_off.json" RESEARCH_CONFIGS="$PWD/$out/profiles.json" RESEARCH_PATH="$path" RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xA0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
exec "$PWD/native_build/offline-build/NovemberReplay" "$PWD/native_inputs/xau_2012_2026.csv" "$PWD/native_inputs/eur_2012_2026.csv" "$PWD/$out/results.json" research "$start" 2026
