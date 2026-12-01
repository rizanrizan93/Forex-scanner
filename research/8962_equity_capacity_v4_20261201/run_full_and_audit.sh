#!/usr/bin/env bash
# Run on a persistent research host, not a LIVE bot instance.
set -euo pipefail
root="${RIZAN_RESEARCH_ROOT:?Set restored V4 research root}"
script_dir="$(cd "$(dirname "$0")" && pwd)"
cd "$root"
export RIZAN_HEAP_LIMIT=0xC0000000
export RIZAN_RESEARCH_ROOT="$root"
# Avoid overlapping replays and leave a durable log even on failure.
exec 9>"$root/.full_replay.lock"
flock -n 9 || { echo 'Another replay owns the lock'; exit 2; }
for cost in 1 2; do
  case_id="V4_FULL_B${cost}_TERMINAL"
  dir="$root/runs/$case_id"
  mkdir -p "$dir"
  receipt="$dir/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost${cost}.json.gz"
  if [[ ! -s "$receipt" ]]; then
    if bash "$script_dir/run_native_v4_speed_verified.sh" "$case_id" "$cost" B > "$dir/native.log" 2>&1; then
      printf '0\n' > "$dir/native.exit"
    else
      rc=$?; printf '%s\n' "$rc" > "$dir/native.exit"; exit "$rc"
    fi
  fi
  test -s "$receipt"
  python "$script_dir/terminal_audit_v4.py" "$receipt" --year 2026 --cost "$cost" --paths 4000 --output "$dir/TERMINAL_AUDIT.json" | tee "$dir/audit.log"
done
# Audit results alone never authorize production trading.
printf '%s\n' 'PAIRED_TERMINAL_AUDIT_FINISHED; LIVE_RELEASE_NOT_AUTHORIZED'
