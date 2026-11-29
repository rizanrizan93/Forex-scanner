#!/bin/bash
set -u
cd /mnt/data/r66
p=$(cat native_runs/continue.pid)
while kill -0 "$p" 2>/dev/null && [ "$(ps -p "$p" -o stat= | cut -c1)" != Z ]; do sleep 2; done
for c in 1 2; do
 ./run_native.sh "native_runs/smc_phase_a/b$c" "$c" B 2012 > "native_runs/smc_phase_a/b$c/run.log" 2>&1
 echo "SMC_B${c}_EXIT=$?"; python audit_native.py
 done
./run_native.sh native_runs/core2012/b2 2 B 2012 > native_runs/core2012/b2/run.log 2>&1
echo "CORE2012_B2_EXIT=$?"; python audit_native.py
