#!/usr/bin/env python3
"""Test a selected F4 arm by removing physically unavailable future inputs."""
import argparse
from pathlib import Path
import json
import os
import shutil
import struct
import subprocess

from native_replay_process import run_native

from build_f4_cohort_book import require, sha, timestamp
from run_f4_2023_ablation import ENV_KEYS, read_receipt, validate_runtime

COMPARISONS = {
    "OrderLedger": ("EntryTime", "ClosingTime"),
    "CashLedger": ("At",),
    "EquityCurve": ("At",),
    "Ledger": ("Entry", "Exit"),
}
VARIANTS = {
    "EPISODE_SCALE_SUPPORT": (False, True, True),
    "EXPANDED_BOOK_CONTROL": (True, False, False),
    "A_ORIGINAL": (False, True, False),
    "A_EXPANDED": (True, True, False),
    "B_ORIGINAL": (False, False, True),
    "AB_EXPANDED": (True, True, True),
    "CROSS_WALLET_EXPANDED": (True, True, True),
}


def trim_csv(source, target, year, time_column=0):
    cutoff = str(year + 1).encode()
    with source.open("rb") as src, target.open("wb") as out:
        out.write(next(src))
        for row in src:
            # Input times are ISO strings. Date order is preserved byte for byte.
            at = row.split(b",", time_column + 1)[time_column]
            if at[:4] < cutoff:
                out.write(row)


def cache_prefix(root, spec, target, end_year):
    target.mkdir()
    (target / "seed").mkdir()
    (target / "market").mkdir()
    inputs = spec["inputs"]
    for symbol in ("xau", "eur", "btc"):
        trim_csv(root / inputs[symbol], target / f"{symbol}.csv", end_year)
    shutil.copyfile(root / inputs["macro"], target / "macro.json")
    cutoff = timestamp(f"{end_year + 1}-01-01T00:00:00Z")
    cutoff_minute = int(cutoff.timestamp() // 60)
    for tape in (root / inputs["seed_dir"]).glob("*.bin"):
        raw = tape.read_bytes()
        require(len(raw) % 40 == 0, "invalid frozen source15 binary width")
        with (target / "seed" / tape.name).open("wb") as out:
            for offset in range(0, len(raw), 40):
                if struct.unpack_from("<q", raw, offset)[0] < cutoff_minute:
                    out.write(raw[offset:offset + 40])
    market_rel = spec["profiles"]["I"]["env"]["RESEARCH_CAAE_SHADOW"][4:]
    max_ticks = ((cutoff.date().toordinal() - 1) * 864000000000)
    daily = Path("market_daily.csv")
    with (root / market_rel / daily).open("rb") as src, (target / "market" / daily).open("wb") as out:
        for row in src:
            if int(row.split(b",", 1)[0]) < max_ticks:
                out.write(row)


def bounded_trace(r, before):
    trace = {
        k: [entry for entry in r[k] if all(timestamp(entry[x]) < before for x in fields)]
        for k, fields in COMPARISONS.items()
    }
    trace["EpisodeGuardRejections"] = [row for row in r["CP220F"].get("EpisodeGuardRejections", []) if timestamp(row["At"]) < before]
    trace["Switches"] = [row for row in r["CP220F"]["Switches"] if timestamp(row["At"]) < before]
    return trace


def main(args):
    plan_path = args.plan.resolve()
    root = plan_path.parent
    plan = json.loads(plan_path.read_text())
    boundary = timestamp(args.compare_before_utc or f"{args.compare_before_year}-01-01T00:00:00Z")
    require(timestamp(f"{args.start}-01-01T00:00:00Z") < boundary
            < timestamp(f"{args.prefix_end_year + 1}-01-01T00:00:00Z"),
            "comparison boundary must fall inside the shortened replay")
    mode, use_a, use_b = VARIANTS[args.variant]
    spec = next(c for c in plan["cohorts"] if c["id"] == f"Y{args.start}_C100")
    profile = spec["profiles"]["I"]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    runtime = args.runtime.resolve()
    for rel, digest in plan["locked_files"].items():
        require(sha(root / rel) == digest, f"changed full input {rel}")
    prefix = out / "prefix"
    cache_prefix(root, spec, prefix, args.prefix_end_year)
    baseline = args.adaptive.resolve() if args.variant == "EPISODE_SCALE_SUPPORT" else args.adaptive.resolve() / args.variant / str(args.cost)
    metadata = json.loads((baseline / "accepted.json").read_text())
    expected_dll = metadata["identity"]["runtime_dll_sha256"]
    require(args.variant in ("CROSS_WALLET_EXPANDED", "EPISODE_SCALE_SUPPORT") or expected_dll == plan["runtime_dll_sha256"],
            "unexpected accepted runtime")
    validate_runtime(runtime, expected_dll)
    full_receipt = baseline / f'{spec["profile_ids"]["I"]}_B_cost{args.cost}.json.gz'
    require(sha(full_receipt) == metadata["receipt_sha256"], "full arm receipt identity")
    source_book = args.adaptive.resolve() / "pairwise.csv" if mode else args.original_book.resolve()
    expected_book = metadata["identity"].get("base_book_sha256", metadata["identity"].get("book_sha256"))
    require(sha(source_book) == expected_book, "full arm book identity")
    shadow = out / "shadow.csv"
    trim_csv(source_book, shadow, args.prefix_end_year)

    env = {k: os.environ[k] for k in ENV_KEYS if k in os.environ}
    env.update(spec["common_env"])
    env.update(RESEARCH_CAAE_SHADOW=str(prefix / "market"), MACRO_DATA=str(prefix / "macro.json"),
               BTC_INPUT=str(prefix / "btc.csv"), SEED_DATA=str(prefix / "seed"),
               RESEARCH_PATH="B", RESEARCH_CONFIGS=str(root / profile["file"]),
               RESEARCH_COST=str(args.cost), RESEARCH_CP220F_GROWTH="1", RESEARCH_CP220F_MATCH_ALL="1",
               CP201_SHADOW_FILE=str(shadow), CP220F_SHADOW_SHA256=sha(shadow))
    if use_a:
        env["RESEARCH_CP220F4_PAIRWISE"] = "1"
    if use_b:
        original_cohort = args.cohort.resolve() if args.cohort else args.adaptive.resolve() / "cohort.csv"
        require(sha(original_cohort) == metadata["identity"]["cohort_sha256"], "full arm cohort identity")
        cohort = out / "cohort.csv"
        trim_csv(original_cohort, cohort, args.prefix_end_year, time_column=2)
        env.update(RESEARCH_CP220F4_COHORT="1", CP220F4_COHORT_FILE=str(cohort),
                   CP220F4_COHORT_SHA256=sha(cohort))

    if args.variant == "CROSS_WALLET_EXPANDED":
        env["RESEARCH_CP220F4_CROSS_WALLET"] = "1"
    if args.variant == "EPISODE_SCALE_SUPPORT":
        env.update(RESEARCH_CP220_F3_EPISODE_GUARD="1", RESEARCH_CP220_F3_EPISODE_SCALE_SUPPORT="1")
    cmd = [str(runtime / "NovemberReplay"), str(prefix / "xau.csv"), str(prefix / "eur.csv"),
           str(out / "result.json"), "annual", str(args.start), str(args.prefix_end_year)]
    with (out / "native.log").open("w") as stream:
        run_native(cmd, stdout=stream, stderr=subprocess.STDOUT, env=env)
    short_receipt = out / full_receipt.name
    full, short = read_receipt(full_receipt), read_receipt(short_receipt)
    short_end = timestamp(short["Summary"]["ActualCutoff"])
    require(boundary < short_end < timestamp(full["Summary"]["ActualCutoff"]), "not a shorter native replay")
    traces = bounded_trace(full, boundary), bounded_trace(short, boundary)
    require(traces[0]["OrderLedger"] and traces[0]["Switches"], "test boundary lacks orders or selector switches")
    results = {
        "variant": args.variant, "cost": args.cost, "start": args.start,
        "short_cutoff": short_end.isoformat(), "compare_before": boundary.isoformat(),
        "full_receipt_sha256": sha(full_receipt), "short_receipt_sha256": sha(short_receipt),
        "physical_input_sha256": {str(p.relative_to(out)): sha(p) for p in prefix.rglob("*") if p.is_file()},
        "shadow_book_sha256": sha(shadow),
        "cohort_book_sha256": sha(cohort) if use_b else None,
        "fields": {k: {"identical": traces[0][k] == traces[1][k],
                       "rows_full": len(traces[0][k]), "rows_short": len(traces[1][k])}
                   for k in traces[0]},
    }
    results["pass"] = all(v["identical"] for v in results["fields"].values())
    (out / "PREFIX_EVIDENCE.json").write_text(json.dumps(results, indent=2) + "\n")
    require(results["pass"], "future-prefix financial or decision trace diverged")
    print(json.dumps(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("plan", "runtime", "adaptive", "original-book", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--variant", choices=VARIANTS, required=True)
    parser.add_argument("--cohort", type=Path)
    parser.add_argument("--start", type=int, choices=(2023, 2024), default=2023)
    parser.add_argument("--cost", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prefix-end-year", type=int, default=2025)
    parser.add_argument("--compare-before-year", type=int, default=2025)
    parser.add_argument("--compare-before-utc")
    main(parser.parse_args())
