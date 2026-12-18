#!/usr/bin/env python3
"""Check a multi-year native seed and CAAE wallet against its frozen 2023 control."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

RESEARCH = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RESEARCH / stage) for stage in ("f3m_a7", "f3m_a7b")]
from qualify_historical_lifecycle import FLAGS, LOCKS, PROFILE, sha, stage_price, verify
from qualify_wallets import read_receipt
from prepare_f4_2023_plan import REF


def main(args):
    required = json.loads((RESEARCH / "f3m_a6c" / "A6D_INTEGRATED_PARITY.json").read_text())
    config = json.loads(args.seed_manifest.read_text())
    for name in ("Eur", "Xau"):
        canonical = args.canonical / f"{name.lower()}.csv"
        if Path(config[name]).resolve() != canonical.resolve():
            raise ValueError("Seed manifest points outside verified canonical input")
        verify(canonical, required["input_sha256"][name.lower()])
    verify(args.canonical / "market" / "market_daily.csv", LOCKS["market/market_daily.csv"])
    for name, digest in LOCKS.items():
        if name.startswith("seed/"):
            verify(args.reference_seed / Path(name).name, digest)

    args.output.mkdir(parents=True, exist_ok=args.resume)
    cutoff = "2026-10-09T20:59:00Z"
    sources = {}
    for symbol in ("xau", "eur", "btc"):
        filename = f"{symbol}.csv"
        sources[symbol] = args.output / filename
        if not args.resume or not sources[symbol].exists():
            stage_price((args.canonical / filename).open("rb"), sources[symbol], 2020, 2026, cutoff)
        verify(sources[symbol], LOCKS[filename])
    original = RESEARCH / "rizan_v8_unified_20261205" / "caae" / "cp136a_frozen" / "profile.json"
    verify(original, PROFILE)
    profile = dict(json.loads(original.read_text())[0], Id="F4C_2023_I", Year=2023, EndYear=2026)
    case_file = args.output / "profile.json"
    case_file.write_text(json.dumps([profile], indent=2) + "\n")
    macro = args.output / "macro_off.json"
    macro.write_bytes(b"[]\n")

    def replay(job):
        build, cost = job
        output = args.output / build / str(cost)
        output.mkdir(parents=True, exist_ok=args.resume)
        receipt_path = output / f"F4C_2023_I_B_cost{cost}.json.gz"
        if args.resume and receipt_path.is_file():
            receipt = read_receipt(receipt_path)
            if receipt[0]["cfg"]["Name"] != "F4C_2023_I_B" or receipt[0]["cfg"]["Cost"] != cost:
                raise ValueError("Resumed receipt identity mismatch")
            return job, receipt
        runtime = args.control if build == "control" else args.candidate
        env = {name: os.environ[name] for name in ("PATH", "HOME", "LANG", "LC_ALL")
               if name in os.environ}
        env.update(FLAGS, BTC_INPUT=str(sources["btc"]), MACRO_DATA=str(macro),
                   RESEARCH_CONFIGS=str(case_file), RESEARCH_COST=str(cost),
                   RESEARCH_PATH="B", CP220F4_REFERENCE_ONLY="1", CP220F4_SHADOW_CAPITAL="100")
        if build == "control":
            env.update(SEED_DATA=str(args.reference_seed),
                       RESEARCH_CAAE_SHADOW=str(args.canonical / "market"))
        else:
            env.update(RESEARCH_F3M_NATIVE_SEED=str(args.seed_manifest),
                       RESEARCH_F3M_CAAE_XAU=str(args.canonical / "xau.csv"))
        with (output / "native.log").open("w") as log:
            subprocess.run([str(args.dotnet), str(runtime / "NovemberReplay.dll"),
                            str(sources["xau"]), str(sources["eur"]), str(output / "out.json"),
                            "annual", "2023", "2026"], check=True, env=env, stdout=log,
                           stderr=subprocess.STDOUT)
        receipt = read_receipt(receipt_path)
        print(build, cost, receipt[0]["EndingBalance"], flush=True)
        return job, receipt

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        builds = dict(pool.map(replay, ((b, c) for b in ("control", "candidate") for c in (1, 2))))
    arms = []
    for cost in (1, 2):
        control, control_fields, control_hash = builds["control", cost]
        candidate, candidate_fields, candidate_hash = builds["candidate", cost]
        arms.append({"cost": cost, "ending": candidate["EndingBalance"],
                     "archive_ending_exact": control["EndingBalance"] == REF["I"][str(cost)],
                     "fields_compared": len(control_fields), "control_receipt_sha256": control_hash,
                     "candidate_receipt_sha256": candidate_hash,
                     "differing_fields": [k for k in sorted(control_fields.keys() | candidate_fields.keys())
                                          if control_fields.get(k) != candidate_fields.get(k)]})
    passed = all(row["archive_ending_exact"] and not row["differing_fields"] for row in arms)
    result = {"classification": "ACTUAL_CP136A_NATIVE_SEED_AND_DAILY_MULTI_YEAR_PARITY",
              "start": "2023-01-01", "input_cutoff": cutoff, "initial": 100,
              "input_sha256": {path.name: sha(path) for path in sources.values()},
              "candidate_runtime_sha256": sha(args.candidate / "NovemberReplay.dll"),
              "passed": passed, "arms": arms}
    (args.output / "A7_SEED_2023_FINANCIAL_PARITY.json").write_text(json.dumps(result, indent=2) + "\n")
    if not passed:
        raise SystemExit("A7 seed and daily multi-year parity failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "control", "candidate", "canonical", "reference-seed", "seed-manifest", "output"):
        parser.add_argument("--" + name, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    main(parser.parse_args())
