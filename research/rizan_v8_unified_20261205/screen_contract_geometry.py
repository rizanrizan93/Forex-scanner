"""Screen economically distinct SOURCE15 geometries in chronological proxy folds."""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

from run_replay import CANONICAL, SIGNALS, V7, digest, verify

LAYOUT = np.dtype([("t", "<i8"), ("row", "<i4"), ("sid", "<i4"),
                   ("side", "<i4"), ("flags", "<i4"), ("atr", "<f8"), ("anchor", "<f8")])
SHADOW_SOURCE = V7 / "cp12/cp12a_seed.py"
source = SHADOW_SOURCE.read_text()
start, end = source.index("@njit(cache=True)\ndef shadow("), source.index("\ndef select(")
exec(compile(source[start:end].replace("@njit(cache=True)", "@njit"), str(SHADOW_SOURCE), "exec"))

STOPS = (.35, .75, 1.25, 1.75)
TARGETS = (1.5, 2, 3, 4, 5, 8)
HOLDS = (120, 240, 480)
STOP_MULTIPLIERS = (.8, 1., 1.2)
TARGET_MULTIPLIERS = (.75, 1., 1.25)


@njit
def price_outcomes(t, o, h, l, spread, j, signals, geometries, sid):
    n, nchoices = len(j), len(geometries)
    out = np.empty((n, nchoices, 2))
    closed = np.empty((n, nchoices, 2), dtype=np.int64)
    for i in range(n):
        p = signals[i]
        for g in range(nchoices):
            sl, tp, hold = geometries[g]
            for k in range(2):
                settled, result = shadow(t, o, h, l, spread, j[i], p["side"], p["atr"],
                                         p["anchor"], sid, sl, tp, int(hold), k + 1)
                out[i, g, k] = result
                closed[i, g, k] = settled
    return out, closed


def cutoff(year):
    return int(pd.Timestamp(f"{year}-01-01", tz="UTC").value // 60_000_000_000)


def screen(args):
    verify(args.inputs, CANONICAL)
    verify(args.source15, SIGNALS)
    native_profile = json.loads((V7 / "cp17/source15/profile.json").read_text())
    modules = {m["Id"]: m for m in native_profile[0]["Seed"]["Modules"]}
    combinations = list(itertools.product(STOP_MULTIPLIERS, TARGET_MULTIPLIERS, HOLDS))
    folds = [(2015, 2019), (2019, 2023), (2023, 2027)]
    result = {f"{start}-{stop - 1}": {"control_log": [0., 0.], "selected_log": [0., 0.],
                "control_observations": [0, 0], "selected_observations": [0, 0],
                "selection": []} for start, stop in folds}
    unique_contracts, evaluated = set(), 0
    for sid, name in enumerate(("eur_2012_2026.csv", "xau_2012_2026.csv")):
        signal_file = args.source15 / f"source15_symbol{sid}.bin"
        signals = np.fromfile(signal_file, LAYOUT)
        cols = ["timestamp", "open", "high", "low"] + (["spread"] if sid else [])
        df = pd.read_csv(args.inputs / name, usecols=cols, parse_dates=["timestamp"], date_format="ISO8601")
        time = df["timestamp"].array.asi8 // 60_000_000_000
        o, h, l = (df[field].to_numpy() for field in ("open", "high", "low"))
        spread = df["spread"].to_numpy() if sid else np.full(len(df), .00001)
        for family in np.unique(signals["flags"] >> 8):
            sample = signals[(signals["flags"] >> 8) == family]
            times = sample["t"]
            locations = np.searchsorted(time, times)
            if np.any(locations >= len(time)) or np.any(time[locations] != times):
                raise ValueError("Unaligned native candidate")
            m = modules[int(family)]
            stop, target, hold = STOPS[m["Sl"]], TARGETS[m["Tp"]], (30, 60, 120, 240, 480)[m["Hold"]]
            geometries = np.array([(stop * a, target * b, c) for a, b, c in combinations])
            original = combinations.index((1., 1., hold))
            shadow, resolved = price_outcomes(time, o, h, l, spread, locations, sample, geometries, sid)
            # Fixed normalized risk for geometry comparison, not native wallet sizing.
            log = np.log(np.maximum(1e-12, 1 + .02 * shadow))
            mature = resolved.max(axis=2)
            evaluated += len(sample) * len(combinations) * 2
            unique_contracts.update((sid, int(family), *geometry) for geometry in geometries)
            for start, stop in folds:
                row = result[f"{start}-{stop - 1}"]
                train = (times[:, None] < cutoff(start)) & (mature < cutoff(start))
                n = train.sum(axis=0)
                score = (log * train[:, :, None]).sum(axis=0) / np.maximum(n[:, None], 1)
                score = np.where(n >= 32, score.min(axis=1), -np.inf)
                best = int(np.argmax(score)) if np.isfinite(score).any() else original
                for label, index in (("control", original), ("selected", best)):
                    test = (times >= cutoff(start)) & (times < cutoff(stop)) & (mature[:, index] < cutoff(stop))
                    row[f"{label}_log"] = (np.array(row[f"{label}_log"]) + log[test, index].sum(axis=0)).tolist()
                    row[f"{label}_observations"] = (np.array(row[f"{label}_observations"]) + test.sum()).tolist()
                row["selection"].append({"symbol": ("EURUSD", "XAUUSD")[sid], "family": int(family),
                                         "train_pairs": int(n[best]), "choice": geometries[best].tolist(),
                                         "original": geometries[original].tolist()})
    receipt = {"classification": "proxy normalized per-signal log returns, before shared wallet and broker constraints",
               "preregistration": "CP28_GEOMETRY_PREREG.json",
               "distinct_module_geometry_combinations": len(unique_contracts), "priced_signal_cost_scenarios": evaluated,
               "canonical_inputs": CANONICAL, "source_tapes": SIGNALS,
               "proxy_shadow_source_sha256": digest(SHADOW_SOURCE), "folds": result}
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--source15", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    screen(parser.parse_args())
