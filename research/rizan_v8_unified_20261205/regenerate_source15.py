"""Recover fixed SOURCE15 configuration and regenerate prospective input fixtures."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
import pandas as pd

from restore_source15 import FREEZE, PIN, git_file
from run_replay import SIGNALS, V7, digest, verify


def load_frame(path, symbol):
    fields = ["timestamp", "open", "high", "low", "close"] + (["spread"] if symbol else [])
    frame = pd.read_csv(path, usecols=fields, parse_dates=["timestamp"], date_format="ISO8601")
    frame = frame.set_index("timestamp")
    if not frame.index.is_unique or not frame.index.is_monotonic_increasing:
        raise ValueError(f"Invalid chronology in {path}")
    return frame


def import_generator(temp):
    package = Path(temp)
    (package / "signal_generators.py").write_bytes(git_file(f"{FREEZE}/signal_generators.py"))
    sys.path.insert(0, str(package))
    spec = importlib.util.spec_from_file_location("cp17_source", V7 / "cp17/cp17_source.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(inputs, before, module, policy, expected=None):
    cutoff = int(before.timestamp() // 60)
    frames = [load_frame(inputs / f"{code}_2012_2026.csv", i)
              for i, code in enumerate(("eur", "xau"))]
    add = json.loads(git_file(f"{FREEZE}/FREEZE_LOCK.json"))["extra"]
    tapes = []
    chosen = {}
    for i, frame in enumerate(frames):
        families = policy[str(i)]
        legacy_ids = [int(k) for k in families if int(k) in module.KEYS]
        raw = module.raw_legacy(frame, cutoff, [module.KEYS[k] for k in legacy_ids])
        extra_open = module.opengenerate(frame, i, cutoff)
        extra_cross = module.crossgenerate(frame, frames[1-i], i, cutoff)
        out = []
        chosen[str(i)] = {}
        for k, flag in families.items():
            j = int(k)
            if j in add_ids(add):
                source = add[k]
                rows = (extra_open if source["kind"] == "open" else extra_cross)[tuple(source["key"])]
                q = np.zeros(len(rows), module.DT)
                q["t"], q["side"], q["atr"], q["anchor"] = rows[:, 0], rows[:, 2], rows[:, 3], rows[:, 4]
                q["symbol"], q["trend"] = i, 1 + (j << 8)
            elif j == 1:
                q = module.family1(frame, cutoff)
            else:
                shape = module.asia9(frame, cutoff) if j == 9 else raw[module.KEYS[j]]
                if expected is None:
                    q = module.pack(frame, shape, i, j, flag)
                else:
                    old = expected[i][(expected[i]["trend"] >> 8) == j]
                    for flag in (False, True):
                        q = module.pack(frame, shape, i, j, flag)
                        if old.tobytes() == q.tobytes():
                            break
                    else:
                        raise ValueError(f"No exact archived configuration for symbol {i}, module {j}")
            out.append(q)
            chosen[str(i)][k] = flag
        tape = np.concatenate(out)
        tape = tape[np.lexsort((tape["trend"], tape["t"]))]
        if expected is not None and tape.tobytes() != expected[i].tobytes():
            raise ValueError(f"Canonical policy reproduction diverged for symbol {i}")
        tapes.append(tape)
    return tapes, chosen


def add_ids(descriptors):
    return {int(k) for k in descriptors}


def regenerate(inputs, output, policy, cutoff, verified_source15=None):
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        module = import_generator(tmp)
        expected = None
        if verified_source15 is not None:
            verify(verified_source15, SIGNALS)
            expected = [np.fromfile(verified_source15 / f"source15_symbol{i}.bin", dtype=module.DT)
                        for i in (0, 1)]
            policy = {str(i): {str(k): None for k in sorted(np.unique(q["trend"] >> 8))}
                      for i, q in enumerate(expected)}
        tapes, chosen = build(inputs, cutoff, module, policy, expected)
        hashes = {}
        for i, tape in enumerate(tapes):
            name = f"source15_symbol{i}.bin"
            tape.tofile(output / name)
            hashes[name] = {"rows": len(tape), "sha256": digest(output / name)}
    result = {"geometry_commit": PIN, "cutoff": cutoff.isoformat(),
              "fixed_filter_flags": chosen, "exact_archived_source15": expected is not None,
              "derived_signal_hashes": hashes}
    (output / "generation.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--cutoff", type=pd.Timestamp, default=pd.Timestamp("2026-11-13T03:00:00Z"))
    seed = p.add_mutually_exclusive_group(required=True)
    seed.add_argument("--verified-source15", type=Path)
    seed.add_argument("--policy", type=Path)
    args = p.parse_args()
    fixed = json.loads(args.policy.read_text())["fixed_filter_flags"] if args.policy else None
    regenerate(args.inputs, args.output, fixed, args.cutoff, args.verified_source15)
