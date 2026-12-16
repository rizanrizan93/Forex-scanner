#!/usr/bin/env python3
"""Reuse validated native reference receipts in a later start's cohort comparison."""
import argparse
import errno
import json
import os
from pathlib import Path
import shutil

from build_f4_cohort_book import require, sha


def merge(manifests, primary_id, out):
    out.mkdir(parents=True, exist_ok=False)
    runtimes, cohorts, specs = set(), {}, {}
    sources = []
    for manifest in manifests:
        base = manifest.parent
        records = json.loads(manifest.read_text())
        plan_path = base / records["plan"]
        require(sha(plan_path) == records["plan_sha256"], "native plan SHA mismatch")
        plan = json.loads(plan_path.read_text())
        require(records["schema"] == "CP220F4C_NATIVE_COHORT_V1"
                and records["provenance"] == "ACTUAL_NATIVE_REPLAY", "invalid evidence schema")
        runtimes.add(plan["runtime_dll_sha256"])
        require(set(r["id"] for r in records["cohorts"]) == set(c["id"] for c in plan["cohorts"]),
                "incomplete donor reference grid")
        sources.append({"plan_sha256": sha(plan_path), "manifest_sha256": sha(manifest)})
        for spec in plan["cohorts"]:
            require(spec["id"] not in specs, "duplicate cohort ID")
            specs[spec["id"]] = spec
        for cohort in records["cohorts"]:
            joined = {"id": cohort["id"], "arms": {}}
            for mode, arms in cohort["arms"].items():
                joined["arms"][mode] = {}
                for cost, arm in arms.items():
                    src = (base / arm["receipt"]).resolve()
                    require(src.is_relative_to(base) and sha(src) == arm["receipt_sha256"], "receipt SHA mismatch")
                    rel = Path(cohort["id"]) / mode / cost / src.name
                    dst = out / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        os.link(src, dst)
                    except OSError as exc:
                        if exc.errno != errno.EXDEV:
                            raise
                        shutil.copyfile(src, dst)
                    joined["arms"][mode][cost] = {"receipt": str(rel), "receipt_sha256": arm["receipt_sha256"]}
            cohorts[cohort["id"]] = joined
    require(len(runtimes) == 1 and primary_id in specs, "consistent native runtime and primary required")
    merged_plan = {
        "schema": "CP220F4C_PLAN_V1", "provenance": "ACTUAL_NATIVE_REPLAY",
        "scope": "cohort book evidence only; replay uses independently pinned primary inputs",
        "primary_id": primary_id, "runtime_dll_sha256": runtimes.pop(),
        "sources": sources, "cohorts": list(specs.values()),
    }
    path = out / "plan.json"
    path.write_text(json.dumps(merged_plan, indent=2) + "\n")
    merged = {
        "schema": "CP220F4C_NATIVE_COHORT_V1", "provenance": "ACTUAL_NATIVE_REPLAY",
        "plan": path.name, "plan_sha256": sha(path), "cohorts": list(cohorts.values()),
    }
    manifest = out / "native_manifest.json"
    manifest.write_text(json.dumps(merged, indent=2) + "\n")
    print(manifest, sha(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifests", type=Path, nargs="+", required=True)
    parser.add_argument("--primary", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    merge([m.resolve() for m in args.manifests], args.primary, args.out.resolve())
