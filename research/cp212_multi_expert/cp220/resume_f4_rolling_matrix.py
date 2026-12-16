#!/usr/bin/env python3
"""Resume pinned historical F4 controls and same-start cohort challengers."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from build_f4_cohort_book import require, sha
from prepare_f4_rolling_window import prepare
from run_f4_rolling_window import run


def archive_for(year, continuous, archives):
    if continuous:
        return archives / "upstream_continuation.json"
    if year in (2012, 2019):
        return archives / "upstream_full_audit.json"
    if year in (2013, 2025, 2026):
        return archives / "upstream_extension.json"
    if year in (2014, 2022):
        return archives / "upstream_extension2.json"
    return archives / "upstream_continuation.json"


def finish(window, root, archives, runtime, evidence, jobs):
    continuous = window == "continuous"
    year = 2012 if continuous else int(window)
    require(year not in (2023, 2024), "use the protected pilot plan for 2023 or 2024")
    stage = root / "priority" / window
    plan = stage / "plan.json"
    target = evidence / window
    stored = target / "native" / "plan.json"
    accepted = [target / "control" / variant / str(cost) / "accepted.json"
                for variant in ("F3_CONTROL", "B_ORIGINAL") for cost in (1, 2)]
    if stored.exists() and all(path.is_file() for path in accepted):
        plan_sha = sha(stored)
        runtime_sha = sha(runtime / "NovemberReplay.dll")
        for path in accepted:
            row = json.loads(path.read_text())
            identity = row["identity"]
            receipts = list(path.parent.glob("*.json.gz"))
            require(len(receipts) == 1 and sha(receipts[0]) == row["receipt_sha256"]
                    and identity["plan_sha256"] == plan_sha and identity["runtime_dll_sha256"] == runtime_sha
                    and identity["start"] == year and identity["variant"] == path.parent.parent.name
                    and identity["cost"] == int(path.parent.name), "accepted receipt changed")
        return
    if not plan.exists():
        prepare(argparse.Namespace(
            year=year, continuous=continuous, audit=archive_for(year, continuous, archives),
            out=stage, recovered=root, profile=root / "pilot/profiles/original_cp136a.json",
            capitals=[100],
        ))
    require(not stored.exists() or sha(stored) == sha(plan), "recovered plan differs from existing receipts")
    run(plan, runtime, target, jobs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("recovered", "archives", "runtime", "evidence"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--windows", nargs="+", choices=[*(str(x) for x in range(2012, 2027)), "continuous"],
                        required=True)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    failed = []
    for window in args.windows:
        try:
            finish(window, args.recovered.resolve(), args.archives.resolve(), args.runtime.resolve(),
                   args.evidence.resolve(), args.jobs)
        except (ValueError, OSError, subprocess.CalledProcessError) as e:
            print(f"WINDOW_REQUIRES_INSPECTION {window} {e}", file=sys.stderr, flush=True)
            failed.append(window)
        else:
            print(f"FINISHED_WINDOW {window}", flush=True)
    if failed:
        raise SystemExit(1)
