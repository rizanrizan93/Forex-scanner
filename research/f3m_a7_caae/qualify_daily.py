#!/usr/bin/env python3
"""Compare minute-driven CAAE with the archived daily-file CP136A wallet."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys

RESEARCH = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RESEARCH / stage) for stage in ("f3m_a7", "f3m_a7b")]
from qualify_historical_lifecycle import FLAGS, sha, verify
from qualify_wallets import read_receipt


def main(args):
    a7 = args.a7
    report = json.loads((a7 / "A7_HISTORICAL_FINANCIAL_PARITY.json").read_text())
    if not report["passed"]:
        raise ValueError("A7 control comparison did not pass")
    locked = report["input_sha256"]
    canonical_lock = json.loads((RESEARCH / "f3m_a6c" / "A6D_INTEGRATED_PARITY.json").read_text())
    xau = args.canonical / "xau.csv"
    verify(xau, canonical_lock["input_sha256"]["xau"])
    for name in ("xau.csv", "eur.csv", "btc.csv"):
        verify(a7 / "prices" / name, locked[name])
    for name in ("base40057_symbol0.bin", "base40057_symbol1.bin"):
        verify(args.seed / name, locked[f"seed/{name}"])
    verify(a7 / "macro_off.json", locked["macro_off.json"])
    verify(a7 / "I.json", locked["profile/I.json"])

    args.output.mkdir(parents=True, exist_ok=False)
    seed_manifest = None
    if args.seed_source:
        manifest = {"Eur": str(args.canonical / "eur.csv"), "Xau": str(xau)}
        source_files = {
            "RawProfile": "cp136/research/rizan_v7_20261204/cp17/source15/profile.json",
            "RiskProfile": "cp136/research/rizan_v8_unified_20261205/cp117_frozen/profile.json",
        }
        source_lock = dict(line.strip().split(maxsplit=1)[::-1] for line in
                           (args.seed_source / "SHA256SUMS").read_text().splitlines())
        for key, name in source_files.items():
            path = args.seed_source / name
            verify(path, source_lock.get(name) or source_lock["./" + name])
            manifest[key] = str(path)
        verify(Path(manifest["Eur"]), canonical_lock["input_sha256"]["eur"])
        seed_manifest = args.output / "native_seed_inputs.json"
        seed_manifest.write_text(json.dumps(manifest, indent=2) + "\n")

    def compare(case):
        initial, cost = case
        output = args.output / f"I-{initial}-{cost}"
        output.mkdir()
        filename = f"F4C_2026_I_B_cost{cost}.json.gz"
        baseline = (a7 / "control" / "I" / str(cost) / filename if initial == 100 else
                    args.isolated / f"I-{initial}-{cost}" / filename)
        settings = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "LC_ALL") if k in os.environ}
        settings.update(FLAGS, MACRO_DATA=str(a7 / "macro_off.json"), SEED_DATA=str(args.seed),
                        BTC_INPUT=str(a7 / "prices" / "btc.csv"), RESEARCH_CONFIGS=str(a7 / "I.json"),
                        RESEARCH_PATH="B", RESEARCH_COST=str(cost), CP220F4_REFERENCE_ONLY="1",
                        CP220F4_SHADOW_CAPITAL=str(initial), RESEARCH_F3M_CAAE_XAU=str(xau))
        if seed_manifest is not None:
            settings.pop("SEED_DATA")
            settings["RESEARCH_F3M_NATIVE_SEED"] = str(seed_manifest)
        with (output / "native.log").open("w") as log:
            subprocess.run([str(args.dotnet), str(args.runtime / "NovemberReplay.dll"),
                            str(a7 / "prices" / "xau.csv"), str(a7 / "prices" / "eur.csv"),
                            str(output / "out.json"), "annual", "2026", "2026"],
                           env=settings, check=True, stdout=log, stderr=subprocess.STDOUT)
        _, expected, before = read_receipt(baseline)
        summary, actual, after = read_receipt(output / filename)
        with gzip.open(output / filename, "rt") as stream:
            applied = json.load(stream)["SeedAudit"]["CaaeApplied"]
        print("CP136A", initial, cost, summary["EndingBalance"], before == after, flush=True)
        return {"initial": initial, "cost": cost, "ending": summary["EndingBalance"],
                "causal_daily_switches": applied,
                "fields_compared": len(expected), "daily_file_receipt_sha256": before,
                "completed_minute_receipt_sha256": after,
                "differing_fields": [name for name in sorted(expected.keys() | actual.keys())
                                     if expected.get(name) != actual.get(name)]}

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        arms = list(pool.map(compare, ((100, 1), (100, 2), (2500, 1), (2500, 2))))
    qualified = all(not arm["differing_fields"] for arm in arms)
    result = {"classification": "ACTUAL_CP136A_CAUSAL_DAILY_INPUT_FINANCIAL_PARITY",
              "start": report["start"], "input_cutoff": report["input_cutoff"],
              "full_xau_sha256": canonical_lock["input_sha256"]["xau"],
              "runtime_sha256": sha(args.runtime / "NovemberReplay.dll"),
              "native_seed_enabled": seed_manifest is not None,
              "external_seed_tape_input": seed_manifest is None,
              "passed": qualified, "arms": arms}
    (args.output / "A7_CAAE_FINANCIAL_PARITY.json").write_text(json.dumps(result, indent=2) + "\n")
    if not qualified:
        raise SystemExit("CAAE financial parity failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "runtime", "a7", "canonical", "seed", "isolated", "output"):
        parser.add_argument("--" + name, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--seed-source", type=lambda value: Path(value).resolve())
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    main(parser.parse_args())
