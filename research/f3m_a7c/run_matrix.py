#!/usr/bin/env python3
"""Resume A8 in one private work directory and run one native job at a time."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import subprocess
import sys

from qualify_medium import PRICE_NAMES, sha
from summarize_matrix import summarize


def record_matrix(root):
    paths = []
    for path in sorted(root.glob("*/MEDIUM_HISTORICAL_PILOT.json")):
        data = json.loads(path.read_text())
        if data["classification"] != "ACTUAL_NATIVE_MEDIUM_HISTORICAL_PILOT":
            continue
        paths.append(path)
        for row in data["cost_arms"]:
            receipt = path.parent / "receipts" / f"Medium-{row['cost']}.json.gz"
            if sha(receipt) != row["receipt_sha256"]:
                raise ValueError(f"Receipt hash mismatch: {receipt}")
    status = root / "matrix-status.json"
    pending = status.with_suffix(".pending")
    pending.write_text(json.dumps(summarize(paths), indent=2) + "\n")
    pending.replace(status)


def run(args):
    jobs = [(True, 2012)] if args.continuous else []
    jobs.extend((False, year) for year in dict.fromkeys(args.years))
    if not jobs:
        raise ValueError("Specify rolling years, continuous, or both")
    root = args.output
    root.mkdir(parents=True, exist_ok=True)
    with (root / "matrix.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        record_matrix(root)
        for continuous, year in jobs:
            label = "continuous-2012" if continuous else f"rolling-{year}"
            output = root / label
            if (output / "MEDIUM_HISTORICAL_PILOT.json").exists():
                print(f"Verified completed {label}", flush=True)
                continue
            complete_receipts = (output / "native.log").exists() and (
                "HISTORICAL_WALLETS 18 FRAMES" in (output / "native.log").read_text())
            if output.exists() and not complete_receipts:
                interrupted = root / (label + ".interrupted." + datetime.now(timezone.utc).isoformat())
                output.rename(interrupted)
                for name in PRICE_NAMES:
                    (interrupted / name).unlink(missing_ok=True)
            command = [sys.executable, str(Path(__file__).with_name("qualify_medium.py")),
                       "--year", str(year), "--dotnet", str(args.dotnet), "--runtime", str(args.runtime),
                       "--canonical", str(args.canonical), "--output", str(output),
                       "--heap-mib", str(args.heap_mib), "--shadow-workers", str(args.shadow_workers),
                       "--discard-staged-prices"]
            staging = args.staging_root / label if args.staging_root and not continuous else output
            if continuous:
                command.append("--continuous")
            elif staging != output:
                command.extend(("--staging-directory", str(staging)))
            if complete_receipts:
                command.append("--review-existing")
            try:
                subprocess.run(command, check=True)
            except subprocess.CalledProcessError:
                if not list((output / "receipts").glob("*.json.gz")):
                    for name in PRICE_NAMES:
                        (staging / name).unlink(missing_ok=True)
                raise
            record_matrix(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "runtime", "canonical", "output"):
        parser.add_argument("--" + name, type=lambda path: Path(path).resolve(), required=True)
    parser.add_argument("--years", type=int, nargs="*", choices=range(2012, 2027), default=list(range(2012, 2027)))
    parser.add_argument("--continuous", action="store_true")
    parser.add_argument("--staging-root", type=lambda path: Path(path).resolve())
    parser.add_argument("--heap-mib", type=int, default=1900)
    parser.add_argument("--shadow-workers", type=int, choices=range(1, 9), default=1)
    run(parser.parse_args())
