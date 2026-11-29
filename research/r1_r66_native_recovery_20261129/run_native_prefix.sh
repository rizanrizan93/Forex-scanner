#!/bin/bash
set -euo pipefail
cd /mnt/data/r66
p="$PWD/native_runs/prefix2020"
export SEED_DATA="$p/seed" BTC_INPUT="$p/inputs/BTCUSD_M1.csv" MACRO_DATA="$PWD/macro_off.json" RESEARCH_CONFIGS="$p/profiles.json" RESEARCH_PATH=B RESEARCH_COST=1 DOTNET_GCHeapHardLimit=0xA0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
# Isolated prefix cache folder so no full-history cached tape can be loaded.
mkdir -p "$p/isolated"
exec "$PWD/native_build/offline-build/NovemberReplay" "$p/inputs/xau_2012_2026.csv" "$p/inputs/eur_2012_2026.csv" "$p/isolated/results.json" research 2012 2020
