#!/usr/bin/env python3
"""Resume a historical window using the locked primary donor grid."""
import argparse
import json
from pathlib import Path

from build_f4_cohort_book import require, sha
from rebuild_f3_shadow_book import from_accepted
from run_f4_2023_ablation import main as compare
from run_f4_native_cohorts import main as reference


def run(plan_path, runtime, out, jobs):
    plan = json.loads(plan_path.read_text())
    primary = next(c for c in plan["cohorts"] if c["id"] == plan["primary_id"])
    year = int(primary["birth_utc"][:4])
    native = out / "native"
    manifest = native / "native_manifest.json"
    if not manifest.exists():
        reference(plan_path, native, runtime, jobs)
    book = out / "original.csv"
    if not book.exists():
        from_accepted(native, year, book)
    expected = plan.get("original_book_sha256")
    require(expected is None or sha(book) == expected, "original book SHA mismatch")
    compare(plan_path, manifest, book, runtime, out / "control", year=year, jobs=jobs,
            selected_arms=["F3_CONTROL:1", "F3_CONTROL:2"])
    compare(plan_path, manifest, book, runtime, out / "control", year=year, jobs=jobs,
            selected_arms=["B_ORIGINAL:1", "B_ORIGINAL:2"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("plan", "runtime", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    run(args.plan.resolve(), args.runtime.resolve(), args.out.resolve(), args.jobs)
