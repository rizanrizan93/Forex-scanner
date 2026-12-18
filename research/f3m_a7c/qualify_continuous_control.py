#!/usr/bin/env python3
"""Replay the original F3 selector contract against an identified continuous book."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from qualify_medium import F3_CONTINUOUS, read_json, read_receipt, sha, verify


FIELDS = ("EndingBalance", "MaxEquityDDPct", "MaxObservedMarginPct", "Baskets", "ActualCutoff",
          "OpenPositions", "ErrorCount", "TotalContributions", "TerminalForcedCloses",
          "AccountingBlock", "Quarantined")
SWITCH_FIELDS = ("At", "From", "To", "Wallet", "Evidence")


def run(args):
    replay = read_json(args.run / "MEDIUM_HISTORICAL_PILOT.json")
    if not replay["continuous"] or replay["start"] != 2012 or replay["xau_admission"] != "archived":
        raise ValueError("Require the completed baseline continuous candidate replay")
    provenance = read_json(args.run / "A8_CONTINUOUS_BOOK_COMPARISON.json")
    original = read_json(F3_CONTINUOUS)
    book_hash = sha(args.book)
    if book_hash not in {original["book_sha256"], provenance["new_reconstruction_sha256"]}:
        raise ValueError("Unknown continuous primary book")
    runtime = args.runtime / "NovemberReplay.dll"
    verify(runtime, replay["runtime_sha256"])
    manifest = read_json(args.run / "wallet-manifest.json")
    for symbol in ("Xau", "Eur", "Btc"):
        verify(Path(manifest[symbol]), original["input_hashes"][symbol.lower() + ".csv"])
    old_main = manifest.pop("Medium")
    candidates = []
    for arm in old_main:
        settings = arm["Settings"]
        for name in ("RESEARCH_CP220F4_PAIRWISE", "RESEARCH_CP220F4_COHORT", "RESEARCH_CP220_F3_EPISODE_GUARD",
                     "RESEARCH_CP220_F3_EPISODE_SCALE_SUPPORT", "RESEARCH_CP220_F3_EPISODE_MEDIUM_ANCHOR"):
            settings.pop(name)
        settings.update(CP220F4_REFERENCE_ONLY="1", CP201_SHADOW_FILE=str(args.book), CP220F_SHADOW_SHA256=book_hash)
        candidates.append(dict(arm, Id=f"F3Control-{settings['RESEARCH_COST']}"))
    manifest["Arms"] = candidates

    args.output.mkdir(parents=True, exist_ok=False)
    manifest_path = args.output / "control-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    receipt_root = args.output / "receipts"
    env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL") if key in os.environ}
    env.update(DOTNET_GCHeapHardLimit=f"{args.heap_mib * 1024**2:X}", DOTNET_gcServer="0")
    with (args.output / "native.log").open("w") as log:
        subprocess.run([str(args.dotnet), str(runtime), "--f3m-a7b-wallets", str(manifest_path),
                        str(receipt_root)], check=True, env=env, stdout=log, stderr=subprocess.STDOUT)
    rows = []
    for group in original["adaptive"]:
        reference, = group
        cost = reference["cost"]
        path = receipt_root / f"F3Control-{cost}.json.gz"
        receipt = read_receipt(path)
        received = receipt["Summary"]
        selector = receipt["CP220F"]
        if (selector["Hash"] != book_hash or not selector["Enabled"] or not selector["MatchAll"]
                or any(selector[key] for key in ("PairwiseEnabled", "CohortEnabled", "AutonomousEvidence"))):
            raise ValueError("Original F3 selector controls were not applied")
        available = {k: received[k] for k in FIELDS}
        expected = {k: reference[k] for k in FIELDS}
        differences = {k: {"candidate": available[k], "original": expected[k]} for k in FIELDS
                       if available[k] != expected[k]}
        flips = [{k: mark[k] for k in SWITCH_FIELDS} for mark in selector["Switches"]]
        rows.append({"cost": cost, "native": available, "frozen": expected,
                     "financial_summary_differences": differences,
                     "switch_trace_exact": flips == reference["selector"]["Switches"], "switches": flips,
                     "receipt_sha256": sha(path)})
    output = {"classification": "CONTINUOUS_F3_POLICY_CONTROL", "runtime_sha256": sha(runtime),
              "book_sha256": book_hash, "original_book_byte_identity": book_hash == original["book_sha256"],
              "historical_market_only": True, "rows": rows}
    (args.output / "A8_CONTINUOUS_F3_CONTROL.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "runtime", "run", "book", "output"):
        parser.add_argument("--" + name, required=True, type=lambda path: Path(path).resolve())
    parser.add_argument("--heap-mib", type=int, default=1900)
    run(parser.parse_args())
