#!/usr/bin/env python3
"""Summarize completed native Medium result files without estimating missing rows."""
import argparse
import json
from pathlib import Path


def summarize(paths, sampled_mc=None):
    mc_by_receipt = {} if sampled_mc is None else {
        row["receipt_sha256"]: row["mc_sampled_equity_p95"]
        for row in sampled_mc["rows"]
    }
    rows = {}
    for path in paths:
        report = json.loads(path.read_text())
        if report["classification"] != "ACTUAL_NATIVE_MEDIUM_HISTORICAL_PILOT":
            raise ValueError(f"Unexpected report type: {path}")
        if {row["cost"] for row in report["cost_arms"]} != {1, 2}:
            raise ValueError(f"Missing paired costs: {path}")
        for row in report["cost_arms"]:
            key = (report["continuous"], report["start"], row["cost"])
            if key in rows:
                raise ValueError(f"Duplicate completed arm: {key}")
            is_full_five_years = not report["continuous"] and report["start"] <= 2021
            balance_target = 10_000_000_000 if report["continuous"] else 1_000_000 if is_full_five_years else None
            rows[key] = {
                "continuous": key[0], "start": key[1], "cutoff": report["input_cutoff"],
                **{k: v for k, v in row.items() if k != "switch_trace"},
                "f3_improvement_pct": 100 * (row["candidate"] / row["f3"] - 1) if row["f3"] else None,
                "mc_sampled_equity_p95": mc_by_receipt.get(row["receipt_sha256"]),
                "mc_controller_in_loop_p95": None,
                "historical_risk_pass": row["floating_dd"] < 60 and row["max_margin"] <= 50,
                "balance_target_met": row["candidate"] >= balance_target if balance_target else None,
                "medium_non_regression": row["candidate"] >= row["medium_frozen"]
                if row["medium_frozen"] is not None else None,
                "operational_errors_clear": row["errors"] == row["open_positions"] == 0,
            }
    pair = {cost: rows.get((False, 2023, cost)) and rows.get((False, 2024, cost)) for cost in (1, 2)}
    adjacent = {str(cost): (rows[(False, 2023, cost)]["candidate"] >= rows[(False, 2024, cost)]["candidate"])
                if pair[cost] else None for cost in (1, 2)}
    required = {(False, year, cost) for year in range(2012, 2027) for cost in (1, 2)}
    required |= {(True, 2012, cost) for cost in (1, 2)}
    return {"classification": "NATIVE_MEDIUM_REPLAY_STATUS", "completed_arms": len(rows),
            "expected_arms": len(required), "adjacent_2023_at_least_2024": adjacent,
            "missing": [{"continuous": c, "start": y, "cost": f} for c, y, f in sorted(required - rows.keys())],
            "rows": [rows[key] for key in sorted(rows)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sampled-mc", type=Path)
    args = parser.parse_args()
    mc = json.loads(args.sampled_mc.read_text()) if args.sampled_mc else None
    args.output.write_text(json.dumps(summarize(args.reports, mc), indent=2) + "\n")
