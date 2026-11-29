#!/usr/bin/env bash
# Research replay only, no broker/live endpoints. Run from an extracted checkpoint.
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"
out=${1:?case directory relative to checkpoint root}
cost=${2:?modeled cost multiplier}
path=${3:-B}
start=${4:-2012}
end=${5:-2026}
seed=${6:-"$ROOT/native_seed"}
exe=${REPLAY_EXE:-"$ROOT/native_build/offline-build/NovemberReplay"}
[[ -x "$exe" ]] || { echo "Extract the verified offline runtime and set REPLAY_EXE" >&2; exit 2; }
[[ -s "$ROOT/$out/profiles.json" ]]
(cd "$ROOT/native_inputs" && sha256sum -c <<'SUMS'
defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7  xau_2012_2026.csv
710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5  eur_2012_2026.csv
9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51  BTCUSD_M1.csv
SUMS
)
# Do not share a cache parent between different tape-start dates.
export SEED_DATA="$seed" BTC_INPUT="$ROOT/native_inputs/BTCUSD_M1.csv" MACRO_DATA="$ROOT/macro_off.json" RESEARCH_CONFIGS="$ROOT/$out/profiles.json" RESEARCH_PATH="$path" RESEARCH_COST="$cost" DOTNET_GCHeapHardLimit=0xA0000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=2
exec "$exe" "$ROOT/native_inputs/xau_2012_2026.csv" "$ROOT/native_inputs/eur_2012_2026.csv" "$ROOT/$out/results.json" research "$start" "$end"
