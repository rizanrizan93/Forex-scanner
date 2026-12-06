"""Audit the ALFRED transform before shortlisted candidates proceed to native causal validation."""

import argparse
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path

from prepare_v9_xau_point_in_time import apply_legacy_observation_floor, contexts, load_vintages, utc, vintage_available
from run_replay import FROZEN_XAU_TAPE, digest


def transform(sources, times, legacy_floor):
    events = {series:load_vintages(source) for series,source in sources.items()}
    if legacy_floor:
        events = {series:apply_legacy_observation_floor(rows) for series,rows in events.items()}
    return list(contexts(events,None,times))


def modified(source, cutoff, prefix):
    rows = []
    for item in source["observations"]:
        row = item.copy()
        when = vintage_available(date.fromisoformat(row["realtime_start"]))
        if prefix:
            if when >= cutoff:
                continue
            end = date.fromisoformat(row["realtime_end"])
            if end != date.max and vintage_available(end + timedelta(days=1)) >= cutoff:
                row["realtime_end"] = date.max.isoformat()
        elif when >= cutoff and row["value"] != ".":
            day = date.fromisoformat(row["date"]).day
            row["value"] = str(Decimal(row["value"]) + (2 if day % 2 else -2))
        rows.append(row)
    return dict(source, count=len(rows), observations=rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--alfred",type=Path,required=True)
    parser.add_argument("--tape",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--legacy-observation-floor",action="store_true")
    args = parser.parse_args()
    if digest(args.tape) != FROZEN_XAU_TAPE:
        raise ValueError("Unexpected frozen raw XAU tape input")
    metadata = json.loads((args.alfred/"manifest.json").read_text())
    files = {series:args.alfred/f"{series}.json" for series in ("DFII10", "DGS10")}
    for series,path in files.items():
        if digest(path) != metadata["series"][series]["sha256"]:
            raise ValueError(f"ALFRED source hash mismatch for {series}")
    sources = {key:json.loads(path.read_text()) for key,path in files.items()}
    times = sorted(utc(row["At"]) for row in json.loads(args.tape.read_text())["Signals"])
    baseline = transform(sources,times,args.legacy_observation_floor)
    report = {}
    for when in ("2016-01-01T00:00:00Z", "2023-01-01T00:00:00Z"):
        cutoff = utc(when)
        prior = [t for t in times if t < cutoff]
        prefix = transform({key:modified(src,cutoff,True) for key,src in sources.items()},prior,args.legacy_observation_floor)
        perturbed = transform({key:modified(src,cutoff,False) for key,src in sources.items()},times,args.legacy_observation_floor)
        if prefix != baseline[:len(prior)] or prefix != perturbed[:len(prior)]:
            raise ValueError(f"ALFRED future data changed the prefix before {when}")
        changed = sum(a != b for a,b in zip(baseline,perturbed))
        if not changed:
            raise ValueError(f"ALFRED perturbation had no measurable effect after {when}")
        report[when] = {"prior_rows_equal":len(prior),"later_rows_changed":changed}
    result = {"scope":"Fixed raw incumbent tape with ALFRED vintage input prefix and future revision perturbation",
              "source_manifest_sha256":digest(args.alfred/"manifest.json"),"candidates":len(baseline),
              "real_yield_coverage":sum(row["dfii10_delta_bp"] is not None for row in baseline),
              "nominal_yield_coverage":sum(row["dgs10_delta_bp"] is not None for row in baseline),
              "physical_vintage_prefix_and_perturbation":report}
    if args.legacy_observation_floor:
        result["legacy_observation_floor"] = True
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result),flush=True)


if __name__ == "__main__":
    main()
