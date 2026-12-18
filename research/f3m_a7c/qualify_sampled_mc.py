#!/usr/bin/env python3
"""Apply the RIZAN V8 sampled-equity block bootstrap to locked native receipts."""
import argparse
import json
from pathlib import Path

import numpy as np

from qualify_medium import read_receipt, sha


WIDTHS = (12, 24, 48, 96)
PATHS = 4000
BASELINE = "ACTUAL_NATIVE_MEDIUM_HISTORICAL_PILOT"
COHORT_DIAGNOSTIC = "ACTUAL_NATIVE_MEDIUM_COHORT_BIRTH_DIAGNOSTIC"


def block_geometry(returns, width):
    count = len(returns) - width + 1
    net = np.zeros(count)
    top = np.zeros(count)
    bottom = np.zeros(count)
    drop = np.zeros(count)
    for offset in range(width):
        net += returns[offset:offset + count]
        np.maximum(top, net, out=top)
        np.minimum(bottom, net, out=bottom)
        np.maximum(drop, top - net, out=drop)
    return np.stack((net, top, bottom, drop), axis=1)


def drawdowns(starts, blocks, tails):
    net = np.zeros(len(starts))
    top = np.zeros(len(starts))
    drop = np.zeros(len(starts))
    for column, keys in enumerate(starts.T):
        geometry = tails if column == starts.shape[1] - 1 else blocks
        change, local_top, local_bottom, inside_drop = geometry[keys].T
        np.maximum(drop, np.maximum(inside_drop, top - net - local_bottom), out=drop)
        np.maximum(top, net + local_top, out=top)
        net += change
    return 1 - np.exp(-drop)


def sample(equity, cost):
    if not np.all(np.isfinite(equity) & (equity > 0)):
        raise ValueError("Sampled equity must be finite and positive")
    returns = np.diff(np.log(equity))
    length = len(returns)
    if length < max(WIDTHS):
        raise ValueError("Sampled equity cannot cover all legacy block widths")
    output = {}
    for width in WIDTHS:
        count = (length + width - 1) // width
        blocks = block_geometry(returns, width)
        tails = block_geometry(returns, length - (count - 1) * width)
        rng = np.random.default_rng(20261205 + width + cost * 1000)
        starts = rng.integers(0, length - width + 1, size=(PATHS, count))
        values = drawdowns(starts, blocks, tails)
        output[str(width)] = {
            "paths": len(values),
            "p95": float(np.quantile(values, .95) * 100),
            "p99": float(np.quantile(values, .99) * 100),
            "breach60": int(np.count_nonzero(values >= .6)),
        }
    return output


def audit(run_directory, expected=BASELINE):
    report_path = run_directory / "MEDIUM_HISTORICAL_PILOT.json"
    report = json.loads(report_path.read_text())
    if report["classification"] != expected:
        raise ValueError(f"Unexpected input classification in {report_path}")
    rows = []
    for row in report["cost_arms"]:
        cost = row["cost"]
        path = run_directory / "receipts" / f"Medium-{cost}.json.gz"
        digest = sha(path)
        if digest != row["receipt_sha256"]:
            raise ValueError(f"Receipt hash mismatch: {path}")
        receipt = read_receipt(path)
        summary = receipt["Summary"]
        equity = np.array([summary["TotalContributions"], *(mark["Equity"] for mark in receipt["EquityCurve"]),
                           summary["EndingEquity"]])
        result = sample(equity, cost)
        rows.append({"continuous": report["continuous"], "start": report["start"], "cost": cost,
                     "receipt_sha256": digest, "equity_observations_with_endpoints": len(equity),
                     "mc_sampled_equity_p95": max(block["p95"] for block in result.values()), "blocks": result})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cohort-births", action="store_true", help="Report experimental cohort risk separately")
    args = parser.parse_args()
    expected = COHORT_DIAGNOSTIC if args.cohort_births else BASELINE
    rows = sorted((row for directory in args.runs for row in audit(directory, expected)),
                  key=lambda row: (row["continuous"], row["start"], row["cost"]))
    if len({(r["continuous"], r["start"], r["cost"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate receipt arms")
    report = {"classification": "SAMPLED_EQUITY_MONTE_CARLO", "input_classification": expected, "numpy_version": np.__version__,
              "scope": "Bootstraps observed historical equity returns. The selector, sizing and broker execution do not run on resampled paths.",
              "legacy_method": "research/rizan_v8_unified_20261205/audit_results.py::sampled_equity",
              "rows": rows}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
