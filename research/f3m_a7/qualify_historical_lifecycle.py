#!/usr/bin/env python3
"""Compare fresh A6D and A7 financial receipts using exact private 2026 data."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "research"
CP220 = RESEARCH / "cp212_multi_expert"
sys.path.insert(0, str(CP220 / "cp220"))
from prepare_f4_2023_plan import FLAGS, LOCKS, PROFILE
from prepare_f4_rolling_window import stage_price

FIELDS = ("Summary", "Ledger", "OrderLedger", "CashLedger", "EquityCurve", "Open",
          "Errors", "CashFlows")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    actual = sha(path)
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}: {actual} != {expected}")
    return actual


def hashes(receipt):
    return {key: hashlib.sha256(json.dumps(value, separators=(",", ":"), ensure_ascii=False,
                                          sort_keys=True, allow_nan=False).encode()).hexdigest()
            for key, value in receipt.items()}


def main(args):
    archive_dir = CP220 / "CP220F4C_HISTORICAL_PILOT_20261216"
    archived = json.loads((archive_dir / "ROLLING_INPUT_LOCK_AUDIT.json").read_text())["2026"]
    archived_controls = json.loads((RESEARCH / "f3m_a5" / "A4_SIX_CONTROL_PARITY.json").read_text())
    controls = {(r["mode"], r["cost"]): r for r in archived_controls["controls"]}
    profile_file = (RESEARCH / "rizan_v8_unified_20261205" / "caae" /
                    "cp136a_frozen" / "profile.json")
    verify(profile_file, PROFILE)
    original = json.loads(profile_file.read_text())[0]

    args.output.mkdir(parents=True, exist_ok=False)
    prices = args.output / "prices"
    prices.mkdir()
    input_hashes = {}
    for name, expected in archived["input_sha256"].items():
        if name == "market/market_daily.csv":
            path = args.canonical / name
        else:
            path = prices / name
            stage_price((args.canonical / name).open("rb"), path, archived["warmup"],
                        archived["end"], archived["cutoff_utc"])
        input_hashes[name] = verify(path, expected)
    for name, expected in LOCKS.items():
        if name.startswith("seed/"):
            input_hashes[name] = verify(args.seed / Path(name).name, expected)

    macro = args.output / "macro_off.json"
    macro.write_bytes(b"[]\n")
    profiles = {}
    for mode in ("I", "X", "M"):
        profile = dict(original, Id=f"F4C_2026_{mode}", Year=2026, EndYear=2026)
        if mode == "X":
            profile.update(Seed=None, EarlyMask=2, EarlyThreshold=1e100)
        elif mode == "M":
            profile.update(Seed=None, EarlyMask=5, EarlyThreshold=1000)
        profiles[mode] = args.output / f"{mode}.json"
        profiles[mode].write_text(json.dumps([profile], indent=2) + "\n")
        input_hashes[f"profile/{mode}.json"] = sha(profiles[mode])
    input_hashes["macro_off.json"] = sha(macro)

    builds = {"control": args.control, "candidate": args.candidate}

    def replay(job):
        build, mode, cost = job
        runtime = builds[build]
        output = args.output / build / mode / str(cost)
        output.mkdir(parents=True)
        env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL")
               if key in os.environ}
        env.update(FLAGS, BTC_INPUT=str(prices / "btc.csv"), MACRO_DATA=str(macro),
                   SEED_DATA=str(args.seed), RESEARCH_CONFIGS=str(profiles[mode]),
                   RESEARCH_COST=str(cost), RESEARCH_PATH="B", CP220F4_REFERENCE_ONLY="1",
                   CP220F4_SHADOW_CAPITAL="100")
        if mode == "I":
            env["RESEARCH_CAAE_SHADOW"] = str(args.canonical / "market")
        cmd = [str(args.dotnet), str(runtime / "NovemberReplay.dll"), str(prices / "xau.csv"),
               str(prices / "eur.csv"), str(output / "out.json"), "annual", "2026", "2026"]
        with (output / "native.log").open("w") as log:
            subprocess.run(cmd, check=True, env=env, stdout=log, stderr=subprocess.STDOUT)
        path = output / f"F4C_2026_{mode}_B_cost{cost}.json.gz"
        with gzip.open(path, "rt") as stream:
            receipt = json.load(stream)
        summary = receipt["Summary"]
        print(build, mode, cost, summary["EndingBalance"], flush=True)
        return job, (summary, hashes(receipt), sha(path))

    jobs = [(build, mode, cost) for build in builds for mode, cost in controls]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        actual = dict(pool.map(replay, jobs))

    result = {"classification": "FRESH_ACTUAL_HISTORICAL_FINANCIAL_LIFECYCLE_PARITY",
              "start": "2026-01-01", "input_cutoff": archived["cutoff_utc"],
              "input_sha256": input_hashes,
              "runtime_sha256": {key: sha(value / "NovemberReplay.dll")
                                 for key, value in builds.items()},
              "required_fields": FIELDS, "arms": []}
    for (mode, cost), reference in controls.items():
        baseline, baseline_hashes, control_receipt = actual["control", mode, cost]
        candidate, candidate_hashes, candidate_receipt = actual["candidate", mode, cost]
        matches = {key: baseline_hashes[key] == candidate_hashes[key] for key in FIELDS}
        result["arms"].append({
            "mode": mode, "cost": cost, "initial": 100, "ending": candidate["EndingBalance"],
            "reference_ending": reference["ending"],
            "protected_ending_exact": baseline["EndingBalance"] == reference["ending"],
            "required_field_matches": matches, "all_exported_fields_match": baseline_hashes == candidate_hashes,
            "receipt_sha256": {"control": control_receipt, "candidate": candidate_receipt},
            "field_sha256": {"control": baseline_hashes, "candidate": candidate_hashes},
        })
    result["passed"] = all(r["protected_ending_exact"] and r["all_exported_fields_match"]
                           and all(r["required_field_matches"].values()) for r in result["arms"])
    (args.output / "A7_HISTORICAL_FINANCIAL_PARITY.json").write_text(
        json.dumps(result, indent=2) + "\n")
    if not result["passed"]:
        raise SystemExit("A7 historical financial parity failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "control", "candidate", "canonical", "seed", "output"):
        parser.add_argument("--" + name, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    main(parser.parse_args())
