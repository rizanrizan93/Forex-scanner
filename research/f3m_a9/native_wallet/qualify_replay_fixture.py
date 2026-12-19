#!/usr/bin/env python3
"""Compare full synthetic historical ledgers before and after the tick-wallet split."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from gzip import open as gzip_open
from hashlib import sha256
import json
from math import sin
import os
from pathlib import Path
from struct import pack
import subprocess
from tempfile import TemporaryDirectory


def create_inputs(root):
    (root / "macro.json").write_text("[]")
    profile = {
        "Id": "fixture", "Mode": "off", "Year": 2026,
        "Seed": {
            "Base": 40057, "Sl": 0, "Tp": 0, "Hold": 0, "Trend": 0,
            "Session": 0, "Risk": 0, "Universe": 1, "Day": 2, "Threshold": 1,
            "SeedOnly": True, "HandoffEquity": 5000,
            "Modules": [{"Id": 1010, "Sl": 0, "Tp": 0, "Hold": 0, "Risk": 0}],
        },
    }
    (root / "profile.json").write_text(json.dumps([profile]))
    start = datetime(2026, 1, 5, tzinfo=timezone.utc)
    series = {
        "eur": (1.1, 0.001, 0.00005, ""),
        "xau": (2620, 3.0, 0.08, ",0.20,0,1,1"),
        "btc": (51300, 40, 0.5, ""),
    }
    with ExitStack() as stack:
        streams = {name: stack.enter_context((root / f"{name}.csv").open("w")) for name in series}
        seeds = stack.enter_context((root / "base40057_symbol0.bin").open("wb"))
        for name, stream in streams.items():
            xau_fields = ",spread,roll,buy_ok,sell_ok" if name == "xau" else ""
            stream.write(f"timestamp,open,high,low,close{xau_fields}\n")
        for minute in range(21 * 1440):
            at = start + timedelta(minutes=minute)
            for name, (base, amplitude, wick, suffix) in series.items():
                bid = base + amplitude * sin(minute / 35)
                close = base + amplitude * sin((minute + 1) / 35)
                high, low = max(bid, close) + wick, min(bid, close) - wick
                streams[name].write(f"{at.isoformat()},{bid:.8f},{high:.8f},{low:.8f},{close:.8f}{suffix}\n")
            if at.weekday() < 5 and at.hour in (8, 10, 14, 16) and at.minute == 0:
                bid = 1.1 + 0.001 * sin(minute / 35)
                side = 1 if at.hour in (8, 14) else -1
                seeds.write(pack("<qiiiidd", int(at.timestamp() // 60), 0, 0, side,
                                 1 + (1010 << 8), 0.0006, bid - side * 0.0004))


def replay(runtime, root, directory, cost, dotnet):
    directory.mkdir(exist_ok=True)
    env = {key: os.environ[key] for key in ("PATH", "LANG", "DOTNET_ROOT") if key in os.environ}
    env.update(RESEARCH_COST=str(cost), RESEARCH_PATH="B", BTC_INPUT=str(root / "btc.csv"),
               MACRO_DATA=str(root / "macro.json"), RESEARCH_CONFIGS=str(root / "profile.json"),
               SEED_DATA=str(root), CP220F4_REFERENCE_ONLY="1", CP220F4_SHADOW_CAPITAL="500")
    command = [dotnet, str(runtime)] if runtime.suffix == ".dll" else [str(runtime)]
    result = subprocess.run(command + [str(root / "xau.csv"), str(root / "eur.csv"),
                            str(directory / f"run-{cost}.json"), "fixture", "2026"],
                            env=env, text=True, capture_output=True, timeout=90)
    if result.returncode:
        raise RuntimeError(result.stderr[-3000:])
    with gzip_open(directory / f"fixture_B_cost{cost}.json.gz", "rb") as receipt:
        return receipt.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--dotnet", default="dotnet")
    args = parser.parse_args()
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        create_inputs(root)
        for cost in (1, 2):
            before = replay(args.reference.resolve(), root, root / "before", cost, args.dotnet)
            after = replay(args.candidate.resolve(), root, root / "after", cost, args.dotnet)
            result = json.loads(after)
            if before != after or not result["OrderLedger"] or not result["Ledger"]:
                raise RuntimeError(f"Historical fixture parity failed at cost {cost}")
            print(json.dumps({"classification": "SYNTHETIC_HISTORICAL_LEDGER_PARITY", "cost": cost,
                              "orders": len(result["OrderLedger"]), "baskets": len(result["Ledger"]),
                              "sha256": sha256(after).hexdigest()}))


if __name__ == "__main__":
    main()
