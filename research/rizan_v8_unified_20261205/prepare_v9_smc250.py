"""Regenerate the original SMC250 raw XAU signal and verify its frozen bytes."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from regenerate_source15 import load_frame
from run_replay import CANONICAL, SIGNALS, digest, verify


HERE = Path(__file__).resolve().parent
REFERENCE = "c2471333ded56e00007ae3ac83624a82cb77afe8"
DONOR = "research/r1_r66_native_recovery_20261129"
CONTRACT_ID = 18
END = pd.Timestamp("2026-11-13T03:00:00Z")
PREFIX = pd.Timestamp("2019-01-01T00:00:00Z")
DT = np.dtype([("t", "<i8"), ("idx", "<i4"), ("symbol", "<i4"), ("side", "<i4"),
               ("trend", "<i4"), ("atr", "<f8"), ("anchor", "<f8")])


def load_original(name):
    return subprocess.check_output(["git", "-C", str(HERE), "show", f"{REFERENCE}:{DONOR}/{name}"])


def build_exact(frame, cutoff, build):
    selected = build(frame, int(cutoff.timestamp() // 60))[60, "compress_break32"]
    selected = selected[(selected[:, 4].astype(np.int64) & 2) == 2]
    tape = np.zeros(len(selected), DT)
    tape["t"] = frame.index.asi8[selected[:, 0].astype(np.int64)] // 60_000_000_000
    tape["symbol"] = 1
    for i, field in enumerate(("side", "atr", "anchor", "trend"), 1):
        tape[field] = selected[:, i]
    return tape


def prepare(inputs, source15, output):
    verify(inputs, CANONICAL)
    verify(source15, SIGNALS)
    source_hashes = {}
    env = {"np": np, "pd": pd, "START": int(pd.Timestamp("2012-01-01T00:00:00Z").timestamp() // 60)}
    for name, func in (("r1_seed_research.py", "agg"), ("smc_session_screen.py", "build")):
        source = load_original(name)
        module = ast.parse(source)
        function, = (node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == func)
        exec(compile(ast.Module(body=[function], type_ignores=[]), name, "exec"), env)
        source_hashes[name] = hashlib.sha256(source).hexdigest()

    frame = load_frame(inputs / "xau_2012_2026.csv", 1)
    tape = build_exact(frame, END, env["build"])
    historical = json.loads(load_original("extended_smc_seed_manifest.json"))
    raw_sha = hashlib.sha256(tape.tobytes()).hexdigest()
    if raw_sha != historical["sha256"] or len(tape) != historical["signals"]:
        raise ValueError(f"Historical SMC250 raw tape does not match: rows={len(tape)}, SHA-256={raw_sha}")
    prefix = build_exact(frame[frame.index < PREFIX], PREFIX, env["build"])
    full_prior = tape[tape["t"] < int(PREFIX.timestamp() // 60)]
    if prefix.tobytes() != full_prior.tobytes() or len(prefix) != historical["prefix_exact"]:
        raise ValueError("SMC250 underwent a change in physical prefix")

    original = np.fromfile(source15 / "source15_symbol1.bin", DT)
    event_keys = {(x["t"], x["side"]) for x in original}
    duplicate_times = sum((x["t"], x["side"]) in event_keys for x in tape)
    tape["trend"] += CONTRACT_ID << 8
    output.mkdir(parents=True)
    file = output / "v9_smc250_xau.bin"
    tape.tofile(file)
    old_profile = json.loads(load_original("native_runs/core2012/smc_hybrid_b1/profiles.json"))[0]
    contract = {k: old_profile["Seed"][k] for k in ("Sl","Tp","Hold","Risk")}
    details = {
        "source_commit": REFERENCE, "source_file_sha256": source_hashes,
        "canonical_xau_sha256": CANONICAL["xau_2012_2026.csv"], "source15_xau_sha256": SIGNALS["source15_symbol1.bin"],
        "raw_sha256": raw_sha, "raw_historical_exact": True, "rows": len(tape),
        "prefix_rows": len(prefix), "physical_prefix_exact": True,
        "source15_same_time_and_side": duplicate_times, "encoded_sha256": digest(file),
        "contract": dict(Id=CONTRACT_ID, **contract)
    }
    (output / "manifest.json").write_text(json.dumps(details, indent=2) + "\n")
    print(json.dumps(details), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("inputs", "source15", "output"):
        parser.add_argument(f"--{option}", required=True, type=Path)
    args = parser.parse_args()
    prepare(args.inputs, args.source15, args.output)
