#!/usr/bin/env bash
# PRIVATE research workstation only. No upload, SSH or broker endpoint.
# Usage: bash reproduce_shadow_case.sh /private/r66 /build/NovemberReplay /private/profile.json /private/out 2012 2018 2019-01-01T00:00:00Z [rank_config.json] [detector_config.json]
set -euo pipefail
private=$(realpath "${1:?restored private research root}")
exe=$(realpath "${2:?verified research native executable}")
profile=$(realpath "${3:?exact one-profile JSON}")
out=$(realpath -m "${4:?new private output directory}")
start=${5:?start year}; end=${6:?end year}; cutoff=${7:?actual cutoff UTC}
shift 7
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
test -x "$exe";test -s "$profile"
test ! -e "$out" || { echo "Refusing to overwrite an existing research output" >&2;exit 2; }
mkdir -p "$out"
(cd "$private/native_inputs" && sha256sum -c <<'SUMS'
defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7  xau_2012_2026.csv
710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5  eur_2012_2026.csv
9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51  BTCUSD_M1.csv
SUMS
)
"$exe" --early-risk-selftest
dotnet run -c Release --project "$here/SeedShadowGenerator.csproj" -- "$profile" "$private/native_seed" "$private/native_inputs" "$out/shadow" "$cutoff" "$@"
export SEED_DATA="$private/native_seed" BTC_INPUT="$private/native_inputs/BTCUSD_M1.csv" MACRO_DATA="$private/macro_off.json" RESEARCH_CONFIGS="$profile"
export DOTNET_PROCESSOR_COUNT=2 DOTNET_gcServer=0
# This initial challenger changes only seed admission; growth logic remains the same.
# Reversible core switching requires authentic separately generated RouterInput.
unset RESEARCH_REVERSIBLE_INPUT RESEARCH_SHADOW_RANKS RESEARCH_NEXT_M1
for kind in control challenger; do
  for path in A B; do
    for cost in 1 2; do
      case_dir="$out/${kind}_${path}${cost}"; mkdir "$case_dir"
      if [[ "$kind" == challenger ]]; then export RESEARCH_SHADOW_RANKS="$out/shadow/seed_shadow_ranks.csv"; else unset RESEARCH_SHADOW_RANKS; fi
      RESEARCH_PATH="$path" RESEARCH_COST="$cost" "$exe" "$private/native_inputs/xau_2012_2026.csv" "$private/native_inputs/eur_2012_2026.csv" "$case_dir/results.json" research "$start" "$end" >"$case_dir/replay.log" 2>&1
      test -s "$case_dir/results.json"
      echo "FINISHED $kind $path$cost; audit raw receipts before reporting"
    done
  done
done
echo "All eight cases returned. Financial acceptance, Monte Carlo and parity audit still required."
