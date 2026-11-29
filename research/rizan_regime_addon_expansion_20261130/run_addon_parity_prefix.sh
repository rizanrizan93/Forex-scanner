#!/bin/bash
set -euo pipefail
cd /mnt/data/r66
mode="$1";out="native_runs/addon_parity/$mode"
exe="$PWD/native_build/offline-build/NovemberReplay";[[ "$mode" != cursor ]] || exe="$PWD/native_build_cursor/offline-build/NovemberReplay"
export SEED_DATA="$PWD/native_seed" BTC_INPUT="$PWD/native_prefix2020_inputs/BTCUSD_M1.csv" MACRO_DATA="$PWD/macro_off.json" RESEARCH_CONFIGS="$PWD/$out/profiles.json" RESEARCH_PATH=B RESEARCH_COST=1 DOTNET_GCHeapHardLimit=0x50000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=1
exec "$exe" "$PWD/native_prefix2020_inputs/xau_2012_2026.csv" "$PWD/native_prefix2020_inputs/eur_2012_2026.csv" "$PWD/$out/results.json" research 2012 2021
