#!/usr/bin/env bash
set -euo pipefail
test "$#" -eq 2 || { echo "usage: bash run_verified_inputs.sh <restored-data-dir> <output-dir>"; exit 2; }
inputs="$(cd "$1" && pwd)"
mkdir -p "$2"
out="$(cd "$2" && pwd)"
root="$(cd "$(dirname "$0")" && pwd)"
cd "$inputs"
sha256sum -c <<'EOF'
defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7  xau_2012_2026.csv
710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5  eur_2012_2026.csv
9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51  BTCUSD_M1.csv
EOF
dotnet build "$root/R10ModuleReplay.csproj" -c Release -o "$out/build"
dotnet "$out/build/R10ModuleReplay.dll" --selftest
sha256sum "$out/build/R10ModuleReplay.dll" > "$out/build.sha256"
for profile in recon v2; do
 for cost in 1 2; do
  dotnet "$out/build/R10ModuleReplay.dll" "$inputs" 2012-01-01 2026-11-13T03:00:00Z "$cost" "$out/$profile-cost$cost.json" "$profile"
 done
done
sha256sum "$out"/*.json > "$out/receipts.sha256"
