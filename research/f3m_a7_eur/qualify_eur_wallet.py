#!/usr/bin/env python3
"""Run M5 donor receipt parity against native EUR growth without a EUR tape."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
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
    reference = json.loads((args.a7 / "A7_HISTORICAL_FINANCIAL_PARITY.json").read_text())
    wallet_run = json.loads((args.wallets / "A7B_HISTORICAL_WALLET_PARITY.json").read_text())
    if not (reference["passed"] and wallet_run["passed"]):
        raise ValueError("Need qualified control receipts")
    checksums = reference["input_sha256"]
    verify(args.a7 / "M.json", checksums["profile/M.json"])
    verify(args.a7 / "macro_off.json", checksums["macro_off.json"])
    for price in ("xau.csv", "eur.csv", "btc.csv"):
        verify(args.a7 / "prices" / price, checksums[price])
    verified = {(row["initial"], row["cost"]): row["isolated_receipt_sha256"]
                for row in wallet_run["arms"] if row["mode"] == "M"}

    args.output.mkdir(parents=True, exist_ok=False)

    def replay(pair):
        initial, cost = pair
        wallet = f"M-{initial}-{cost}"
        output = args.output / wallet
        output.mkdir()
        filename = f"F4C_2026_M_B_cost{cost}.json.gz"
        control = (args.a7 / "control" / "M" / str(cost) / filename if initial == 100 else
                   args.wallets / "isolated" / wallet / filename)
        verify(control, verified[pair])
        env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL") if key in os.environ}
        env.update(FLAGS, MACRO_DATA=str(args.a7 / "macro_off.json"),
                   BTC_INPUT=str(args.a7 / "prices" / "btc.csv"), RESEARCH_CONFIGS=str(args.a7 / "M.json"),
                   RESEARCH_PATH="B", RESEARCH_COST=str(cost), CP220F4_REFERENCE_ONLY="1",
                   CP220F4_SHADOW_CAPITAL=str(initial), RESEARCH_F3M_NATIVE_EUR_GROWTH="1")
        with (output / "native.log").open("w") as log:
            subprocess.run([str(args.dotnet), str(args.runtime / "NovemberReplay.dll"),
                            str(args.a7 / "prices" / "xau.csv"), str(args.a7 / "prices" / "eur.csv"),
                            str(output / "out.json"), "annual", "2026", "2026"],
                           env=env, check=True, stdout=log, stderr=subprocess.STDOUT)
        _, expected, control_hash = read_receipt(control)
        summary, candidate, candidate_hash = read_receipt(output / filename)
        print(wallet, summary["EndingBalance"], candidate_hash == control_hash, flush=True)
        return {"initial": initial, "cost": cost, "ending": summary["EndingBalance"],
                "fields_compared": len(expected),
                "differing_fields": [key for key in sorted(expected.keys() | candidate.keys())
                                     if expected.get(key) != candidate.get(key)],
                "control_receipt_sha256": control_hash, "candidate_receipt_sha256": candidate_hash}

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(replay, product((100, 500, 2500), (1, 2))))
    passed = all(not row["differing_fields"] for row in rows)
    report = {"classification": "ACTUAL_M5_NATIVE_EUR_GROWTH_FINANCIAL_PARITY",
              "start": reference["start"], "input_cutoff": reference["input_cutoff"],
              "mode": "M5 Growth", "runtime_sha256": sha(args.runtime / "NovemberReplay.dll"),
              "passed": passed, "arms": rows}
    (args.output / "A7_EUR_FINANCIAL_PARITY.json").write_text(json.dumps(report, indent=2) + "\n")
    if not passed:
        raise SystemExit("EUR growth financial parity failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "runtime", "a7", "wallets", "output"):
        parser.add_argument("--" + name, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    main(parser.parse_args())
