#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out="$1";cost="$2";path="${3:-B}"
export SEED_DATA="$PWD/native_seed" BTC_INPUT="$PWD/native_phase_a_inputs/BTCUSD_M1.csv" MACRO_DATA="$PWD/macro_off.json" RESEARCH_CONFIGS="$PWD/$out/profiles.json" RESEARCH_PATH="$path" RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0x50000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=1
exec "$PWD/native_module_build/offline-module-build/NovemberReplay" "$PWD/native_phase_a_inputs/xau_2012_2026.csv" "$PWD/native_phase_a_inputs/eur_2012_2026.csv" "$PWD/$out/results.json" research 2012 2019
