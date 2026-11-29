#!/bin/bash
set -u
cd /mnt/data/r66
p=$(cat native_runs/b1/pid)
while kill -0 "$p" 2>/dev/null && [ "$(ps -p "$p" -o stat= | cut -c1)" != Z ]; do sleep 2; done
./run_native.sh native_runs/b2 2 B > native_runs/b2/run.log 2>&1
s=$?; echo "B2_EXIT=$s"; python audit_native.py
./run_native.sh native_runs/core2012/b1 1 B 2012 > native_runs/core2012/b1/run.log 2>&1
s=$?; echo "CORE2012_B1_EXIT=$s"; python audit_native.py
