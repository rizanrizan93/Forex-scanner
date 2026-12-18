#!/usr/bin/env python3
"""Compare all XAU/BTC growth router decisions on checksum-locked historical data."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

RESEARCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RESEARCH / "f3m_a7"))
from qualify_historical_lifecycle import FLAGS, sha, verify


def main(args):
    lock = json.loads((RESEARCH / "f3m_a4" / "A4_RECOVERY_AND_CONTROL_REPORT.json").read_text())
    prices = {asset: args.canonical / f"{asset}.csv" for asset in ("eur", "xau", "btc")}
    input_hashes = {asset: verify(path, lock["recovery"]["continuous"][asset]["sha256"])
                    for asset, path in prices.items()}
    args.output.mkdir(parents=True, exist_ok=False)
    env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL") if key in os.environ}
    common = dict(env, **FLAGS, BTC_INPUT=str(prices["btc"]), CP220F4_REFERENCE_ONLY="1",
                  RESEARCH_F3M_NATIVE_EUR_GROWTH="1", RESEARCH_ROUTER_EXPORT_ONLY="1")
    runtime = args.runtime / "NovemberReplay.dll"
    for name, enabled in (("batch", "0"), ("stream", "1")):
        output = args.output / name
        output.mkdir()
        settings = dict(common, RESEARCH_F3M_ROUTER_STREAM=enabled, RESEARCH_ROUTER_AUDIT_DIR=str(output))
        with (output / "native.log").open("w") as log:
            subprocess.run([str(args.dotnet), str(runtime), str(prices["xau"]), str(prices["eur"]),
                            str(output / "out.json"), "annual", "2012", "2026"], env=settings,
                           check=True, stdout=log, stderr=subprocess.STDOUT)
    comparisons = {}
    for name in ("xau_router.json", "btc_router.json"):
        batch = args.output / "batch" / name
        stream = args.output / "stream" / name
        decisions = json.loads(stream.read_text())
        comparisons[name] = {"decisions": len(decisions), "selected": sum(d["Selected"] for d in decisions),
                             "batch_sha256": sha(batch), "stream_sha256": sha(stream),
                             "exact": batch.read_bytes() == stream.read_bytes()}
    passed = all(result["exact"] for result in comparisons.values())
    result = {"classification": "ACTUAL_GROWTH_ROUTER_CAUSAL_SETTLEMENT_DECISION_PARITY",
              "input_sha256": input_hashes, "runtime_sha256": sha(runtime),
              "reports": comparisons, "passed": passed}
    (args.output / "A7_GROWTH_ROUTER_PARITY.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    if not passed:
        raise SystemExit("Growth router decision parity failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "runtime", "canonical", "output"):
        parser.add_argument("--" + name, type=lambda value: Path(value).resolve(), required=True)
    main(parser.parse_args())
