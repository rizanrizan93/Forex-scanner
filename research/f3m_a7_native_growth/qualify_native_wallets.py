#!/usr/bin/env python3
"""Verify all 18 historical wallets regenerated from the locked M1 inputs."""
import argparse
import gzip
import json
from itertools import product
import os
from pathlib import Path
import subprocess
import sys

RESEARCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RESEARCH / "f3m_a7"))
from qualify_historical_lifecycle import FLAGS, PROFILE, sha, stage_price, verify


def main(args):
    archive = RESEARCH / "cp212_multi_expert" / "CP220F4C_HISTORICAL_PILOT_20261216"
    locked = json.loads((archive / "ROLLING_INPUT_LOCK_AUDIT.json").read_text())["2026"]
    archived = json.loads((RESEARCH / "f3m_a7b" / "A7B_HISTORICAL_WALLET_PARITY.json").read_text())
    references = {(r["mode"], r["initial"], r["cost"]): r for r in archived["arms"]}
    full = json.loads((RESEARCH / "f3m_a4" / "A4_RECOVERY_AND_CONTROL_REPORT.json").read_text())
    inputs = full["recovery"]["continuous"]
    for asset in ("eur", "xau", "btc"):
        verify(args.canonical / f"{asset}.csv", inputs[asset]["sha256"])
    args.output.mkdir(parents=True, exist_ok=False)
    verified_prices = {}
    paths = {}
    for asset in ("eur", "xau", "btc"):
        name = f"{asset}.csv"
        paths[asset] = args.output / name
        stage_price((args.canonical / name).open("rb"), paths[asset], locked["warmup"],
                    locked["end"], locked["cutoff_utc"])
        verified_prices[name] = verify(paths[asset], locked["input_sha256"][name])

    capsules = {
        "Eur": str(args.canonical / "eur.csv"), "Xau": str(args.canonical / "xau.csv"),
        "RawProfile": str(RESEARCH / "rizan_v7_20261204" / "cp17" / "source15" / "profile.json"),
        "RiskProfile": str(RESEARCH / "rizan_v8_unified_20261205" / "cp117_frozen" / "profile.json")
    }
    seed_json = args.output / "native-seed-inputs.json"
    seed_json.write_text(json.dumps(capsules, indent=2) + "\n")
    profile_path = RESEARCH / "rizan_v8_unified_20261205" / "caae" / "cp136a_frozen" / "profile.json"
    verify(profile_path, PROFILE)
    profile = json.loads(profile_path.read_text())[0]
    macro = args.output / "macro-off.json"
    macro.write_bytes(b"[]\n")
    manifest = {"Xau": str(paths["xau"]), "Eur": str(paths["eur"]), "Btc": str(paths["btc"]),
                "Start": 2026, "End": 2026, "NativeSeedInput": str(seed_json), "Arms": []}
    for mode in "IXM":
        donor = dict(profile, Id=f"F4C_2026_{mode}", Year=2026, EndYear=2026)
        if mode == "X":
            donor.update(Seed=None, EarlyMask=2, EarlyThreshold=1e100)
        elif mode == "M":
            donor.update(Seed=None, EarlyMask=5, EarlyThreshold=1000)
        case = args.output / f"{mode}.json"
        case.write_text(json.dumps([donor], indent=2) + "\n")
        for initial, cost in product((100, 500, 2500), (1, 2)):
            settings = dict(FLAGS, MACRO_DATA=str(macro), CP220F4_REFERENCE_ONLY="1",
                            CP220F4_SHADOW_CAPITAL=str(initial), RESEARCH_COST=str(cost),
                            RESEARCH_F3M_ROUTER_STREAM="1")
            if mode == "I":
                settings["RESEARCH_F3M_CAAE_XAU"] = str(args.canonical / "xau.csv")
            manifest["Arms"].append({"Id": f"{mode}-{initial}-{cost}", "Profile": str(case),
                                     "Settings": settings})
    manifest_path = args.output / "wallets.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    runtime = args.runtime / "NovemberReplay.dll"
    output = args.output / "interleaved"
    allowed = ("PATH", "HOME", "LANG", "LC_ALL")
    env = {key: os.environ[key] for key in allowed if key in os.environ}
    with (args.output / "native.log").open("w") as log:
        subprocess.run([str(args.dotnet), str(runtime), "--f3m-a7b-wallets", str(manifest_path),
                        str(output)], env=env, check=True, stdout=log, stderr=subprocess.STDOUT)
    rows = []
    for (mode, initial, cost), reference in references.items():
        path = output / f"{mode}-{initial}-{cost}.json.gz"
        with gzip.open(path, "rt") as f:
            receipt = json.load(f)
        before = reference["isolated_receipt_sha256"]
        actual = sha(path)
        summary = receipt["Summary"]
        rows.append({"mode": mode, "initial": initial, "cost": cost, "ending": summary["EndingBalance"],
                     "floating_dd": summary["MaxEquityDDPct"], "margin": summary["MaxObservedMarginPct"],
                     "baskets": summary["Baskets"], "orders": summary["Orders"], "fields": len(receipt),
                     "reference_receipt_sha256": before, "native_receipt_sha256": actual, "exact": before == actual})
    passed = len(rows) == 18 and all(row["exact"] for row in rows)
    result = {"classification": "ACTUAL_HISTORICAL_NATIVE_SIGNAL_WALLET_PARITY",
              "start": "2026-01-01", "input_cutoff": locked["cutoff_utc"], "price_sha256": verified_prices,
              "seed_profile_sha256": {key: sha(Path(capsules[key])) for key in ("RawProfile", "RiskProfile")},
              "runtime_sha256": sha(runtime), "external_growth_or_seed_tapes": False,
              "passed": passed, "arms": rows}
    (args.output / "A7_NATIVE_WALLETS_PARITY.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Native wallet parity {sum(row['exact'] for row in rows)}/{len(rows)}", flush=True)
    if not passed:
        raise SystemExit("Native wallet parity failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "runtime", "canonical", "output"):
        parser.add_argument("--" + name, type=lambda value: Path(value).resolve(), required=True)
    main(parser.parse_args())
