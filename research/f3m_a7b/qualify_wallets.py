#!/usr/bin/env python3
"""Compare 18 interleaved historical wallets with separate replay processes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "f3m_a7"))
from qualify_historical_lifecycle import FIELDS, FLAGS, hashes, sha, verify


def read_receipt(path):
    with gzip.open(path, "rt") as source:
        receipt = json.load(source)
    return receipt["Summary"], hashes(receipt), sha(path)


def main(args):
    a7 = args.a7
    a7_result = json.loads((a7 / "A7_HISTORICAL_FINANCIAL_PARITY.json").read_text())
    if not a7_result["passed"]:
        raise ValueError("A7 control comparison did not pass")
    verify(args.control / "NovemberReplay.dll", a7_result["runtime_sha256"]["control"])
    locked = a7_result["input_sha256"]
    prices = a7 / "prices"
    macro = a7 / "macro_off.json"
    for asset in ("xau", "eur", "btc"):
        verify(prices / f"{asset}.csv", locked[f"{asset}.csv"])
    for mode in "IXM":
        verify(a7 / f"{mode}.json", locked[f"profile/{mode}.json"])
    verify(macro, locked["macro_off.json"])
    verify(args.market / "market_daily.csv", locked["market/market_daily.csv"])
    for asset in range(2):
        name = f"base40057_symbol{asset}.bin"
        verify(args.seed / name, locked[f"seed/{name}"])

    args.output.mkdir(parents=True, exist_ok=False)
    manifest = {"Xau": str(prices / "xau.csv"), "Eur": str(prices / "eur.csv"),
                "Btc": str(prices / "btc.csv"), "Start": 2026, "End": 2026, "Arms": []}
    wallet_keys = {}
    for mode, initial, cost in product("IXM", (100, 500, 2500), (1, 2)):
        wallet = f"{mode}-{initial}-{cost}"
        settings = dict(FLAGS, MACRO_DATA=str(macro), SEED_DATA=str(args.seed),
                        RESEARCH_COST=str(cost), CP220F4_REFERENCE_ONLY="1",
                        CP220F4_SHADOW_CAPITAL=str(initial))
        if mode == "I":
            settings["RESEARCH_CAAE_SHADOW"] = str(args.market)
        arm = {"Id": wallet, "Profile": str(a7 / f"{mode}.json"), "Settings": settings}
        manifest["Arms"].append(arm)
        wallet_keys[wallet] = mode, initial, cost
    manifest_path = args.output / "wallets.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL") if key in os.environ}
    interleaved = args.output / "interleaved"

    def together():
        with (args.output / "interleaved.log").open("w") as log:
            subprocess.run([str(args.dotnet), str(args.wallets / "NovemberReplay.dll"),
                            "--f3m-a7b-wallets", str(manifest_path), str(interleaved)],
                           env=env, check=True, stdout=log, stderr=subprocess.STDOUT)
        print("Interleaved wallets complete", flush=True)

    def alone(arm):
        wallet = arm["Id"]
        mode, initial, cost = wallet_keys[wallet]
        filename = f"F4C_2026_{mode}_B_cost{cost}.json.gz"
        if initial == 100:
            return wallet, a7 / "control" / mode / str(cost) / filename
        directory = args.output / "isolated" / wallet
        directory.mkdir(parents=True)
        settings = dict(env, **arm["Settings"], BTC_INPUT=manifest["Btc"],
                        RESEARCH_CONFIGS=arm["Profile"], RESEARCH_PATH="B")
        with (directory / "native.log").open("w") as log:
            subprocess.run([str(args.dotnet), str(args.control / "NovemberReplay.dll"),
                            manifest["Xau"], manifest["Eur"], str(directory / "out.json"),
                            "annual", "2026", "2026"],
                           env=settings, check=True, stdout=log, stderr=subprocess.STDOUT)
        print("Isolated wallet complete", wallet, flush=True)
        return wallet, directory / filename

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        interleaved_run = pool.submit(together)
        isolated = dict(pool.map(alone, manifest["Arms"]))
        interleaved_run.result()

    arms = []
    for wallet, (mode, initial, cost) in wallet_keys.items():
        _, solo, solo_sha = read_receipt(isolated[wallet])
        result, shared, shared_sha = read_receipt(interleaved / f"{wallet}.json.gz")
        arms.append({"mode": mode, "initial": initial, "cost": cost,
                     "ending": result["EndingBalance"], "baskets": result["Baskets"],
                     "orders": result["Orders"], "floating_dd": result["MaxEquityDDPct"],
                     "margin": result["MaxObservedMarginPct"],
                     "fields_compared": len(solo),
                     "required_fields_match": {key: solo[key] == shared[key] for key in FIELDS},
                     "differing_fields": [key for key in sorted(solo.keys() | shared.keys())
                                          if solo.get(key) != shared.get(key)],
                     "isolated_receipt_sha256": solo_sha, "interleaved_receipt_sha256": shared_sha})
    passed = all(not arm["differing_fields"] for arm in arms)
    report = {"classification": "ACTUAL_HISTORICAL_DONOR_WALLET_INTERLEAVING",
              "start": a7_result["start"], "input_cutoff": a7_result["input_cutoff"],
              "historical_execution": "frozen sparse synthetic M1 path; same input arrays, separate wallets",
              "a7_report_sha256": sha(a7 / "A7_HISTORICAL_FINANCIAL_PARITY.json"),
              "runtime_sha256": {"control": a7_result["runtime_sha256"]["control"],
                                 "interleaved": sha(args.wallets / "NovemberReplay.dll")},
              "passed": passed, "arms": arms}
    (args.output / "A7B_HISTORICAL_WALLET_PARITY.json").write_text(json.dumps(report, indent=2) + "\n")
    if not passed:
        raise SystemExit("Historical wallet parity failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "control", "wallets", "a7", "market", "seed", "output"):
        parser.add_argument("--" + name, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=3)
    main(parser.parse_args())
