#!/bin/bash
set -eu
cd /mnt/data/r66
# The B1 run is already launched. Wait for it to finish before starting B2.
p=${1:-4005}
while kill -0 "$p" 2>/dev/null && [ "$(ps -p "$p" -o stat= | cut -c1)" != Z ]; do sleep 3; done
./run_native.sh native_runs/core2012/smc_hybrid_b2 2 B 2012 > native_runs/core2012/smc_hybrid_b2/run.log 2>&1
python audit_native.py
