"""Reuse the original R8 data-to-signal builder with one continuous warmup."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from run_replay import CANONICAL, SIGNALS, digest, verify

DONOR = Path(__file__).resolve().parents[1] / "r1_r66_native_recovery_20261129"
PREFIX = pd.Timestamp("2021-01-01", tz="UTC")
DT = np.dtype([
    ("t", "<i8"), ("idx", "<i4"), ("symbol", "<i4"), ("side", "<i4"),
    ("trend", "<i4"), ("atr", "<f8"), ("anchor", "<f8"),
])


def read(path, limit=None):
    columns = ["timestamp", "open", "high", "low", "close"]
    frame = pd.read_csv(path, usecols=columns, nrows=limit)
    frame.index = pd.to_datetime(frame.pop("timestamp"), utc=True)
    if not frame.index.is_unique or not frame.index.is_monotonic_increasing:
        raise ValueError("Expected strictly chronological market input")
    return frame


def sweep(frame, build, cutoff):
    family = (60, 1, 64)
    rows = build(frame, cutoff)[family]
    rows = rows[(rows[:, 1] == -1) & ((rows[:, 4].astype(int) & 4) != 0)]
    index = rows[:, 0].astype(int)
    output = np.zeros(len(rows), dtype=DT)
    output["t"] = frame.index.asi8[index] // 60_000_000_000
    output["idx"] = index
    output["side"] = -1
    output["trend"] = (17 << 8) | rows[:, 4].astype(int)
    output["atr"], output["anchor"] = rows[:, 2], rows[:, 3]
    return output


def main(args):
    verify(args.inputs, CANONICAL)
    verify(args.source15, SIGNALS)
    sys.path.insert(0, str(DONOR))
    from r1_seed_research import build

    source = args.inputs / "eur_2012_2026.csv"
    frame = read(source)
    terminal = int(pd.Timestamp("2026-11-13T03:00:00Z").value // 60_000_000_000)
    tape = sweep(frame, build, terminal)
    cut_minute = int(PREFIX.value // 60_000_000_000)
    count = frame.index.searchsorted(PREFIX)
    del frame
    prefix = sweep(read(source, limit=count), build, cut_minute)
    if prefix.tobytes() != tape[tape["t"] < cut_minute].tobytes():
        raise ValueError("R8 signal prefix differs from the full-window prefix")

    incumbent = np.fromfile(args.source15 / "source15_symbol0.bin", dtype=DT)
    base = incumbent[incumbent["side"] == -1]["t"]
    coincident = np.isin(tape["t"], base)
    if not len(tape) or coincident.all():
        raise ValueError("R8 adds no independent EURUSD short opportunities")
    args.out.mkdir(parents=True, exist_ok=False)
    artifact = args.out / "r8_eur_sweep.bin"
    tape.tofile(artifact)
    manifest = {
        "generator_sha256": digest(DONOR / "r1_seed_research.py"),
        "canonical_eur_sha256": CANONICAL["eur_2012_2026.csv"],
        "source15_eur_sha256": SIGNALS["source15_symbol0.bin"],
        "r8_tape_sha256": digest(artifact),
        "rows": len(tape),
        "prefix_rows": len(prefix),
        "physical_prefix": PREFIX.isoformat(),
        "prefix_exact": True,
        "source15_matching_timestamp_side": int(coincident.sum()),
        "source15_nonmatching_timestamp_side": int((~coincident).sum()),
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("inputs", "source15", "out"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    main(parser.parse_args())
