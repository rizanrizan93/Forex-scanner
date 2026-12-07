"""Audit completed CP87 wallets and distinguish modeled insolvency from a valid terminal."""

import argparse
import gzip
import json
import math
from pathlib import Path

import numpy as np

from run_replay import digest
from run_max_growth_replay import CANONICAL, CACHES, RECOVERED
from audit_results import sampled_equity

CUTOFF = "2026-11-13T03:00:00Z"


def audit(directory):
    run = json.loads((directory / "run.json").read_text())
    code = int((directory / "exit_code").read_text())
    if code:
        return {"run": run, "status": "REPLAY_FAILED", "exit_code": code}
    archive, = directory.glob("*.json.gz")
    with gzip.open(archive, "rt") as stream:
        data = json.load(stream)
    summary, annual, orders = data["Summary"], data["Annual"], data["OrderLedger"]
    config = summary["cfg"]
    if (run["inputs"] != CANONICAL or run["seed"] != RECOVERED or run["core_signal_caches"] != CACHES
            or config["Cost"] != run["cost"] or config["Leverage"] != 200
            or not all(config[name] for name in ("Xau", "Eur", "Btc"))
            or config["Adverse"] or summary["TotalContributions"] != 100 or data["CashFlows"]
            or data.get("MaxGrowthDiagnostic", False) != (run["mode"] in ("growth", "full", "expand", "full-regime"))
            or data.get("MaxGrowthSizingDiagnostic", False) != (run["mode"] == "sizing")
            or data.get("MaxGrowthSeedDiagnostic", False) != (run["mode"] in ("full", "expand", "full-regime"))
            or data.get("MaxGrowthCapitalHandoffRemoved", False) != (run["mode"] == "full-regime")):
        raise ValueError(f"Replay configuration mismatch: {directory}")
    residual = 100 + math.fsum(trade["NetProfit"] for trade in orders) - summary["EndingBalance"]
    if abs(residual) > max(.01, abs(summary["EndingBalance"]) * 1e-10) or len(orders) > summary["Orders"]:
        raise ValueError(f"Unreconciled cumulative cash or orders: {directory}")
    if (summary["ActualCutoff"] != CUTOFF or [row["Year"] for row in annual] != list(range(2012, 2027))
            or annual[0]["Start"] != 100 or annual[-1]["End"] != summary["EndingBalance"]
            or any(row["Deposits"] for row in annual)
            or any(not math.isclose(left["End"], right["Start"], rel_tol=1e-12, abs_tol=.01)
                   for left, right in zip(annual, annual[1:]))
            or not summary["ClockMonotonic"] or summary["OpenPositions"] or data["Open"]):
        raise ValueError(f"Incomplete replay continuity or terminal state: {directory}")
    quarantined = bool(summary["AccountingBlock"] or summary["Quarantined"] or summary["ErrorCount"])
    eq = np.array([100, *(row["Equity"] for row in data["EquityCurve"]), summary["EndingEquity"]])
    mc = sampled_equity(eq, run["cost"]) if np.all(np.isfinite(eq)) and np.all(eq > 0) else None
    return {
        "run": run,
        "status": "NATIVE_QUARANTINED" if quarantined else "NATIVE_TERMINAL",
        "receipt_sha256": digest(archive),
        "ending_balance": summary["EndingBalance"],
        "floating_dd_pct": summary["MaxEquityDDPct"],
        "highest_margin_pct": summary["MaxObservedMarginPct"],
        "minimum_equity": summary["MinimumEquity"],
        "basket_count": summary["Baskets"],
        "basket_per_month": summary["Baskets"] / 179,
        "order_requests": summary["Orders"],
        "settled_orders": len(orders),
        "max_open_positions": data["Diagnostics"]["MaximumSimultaneousPositions"],
        "ending_balance_2018": annual[6]["End"],
        "graduation_balance": data["SeedAudit"]["GraduationBalance"],
        "graduated_utc": data["SeedAudit"]["GraduatedUtc"],
        "annual_ending_balance": {row["Year"]: row["End"] for row in annual},
        "ledger_residual_usd": residual,
        "native_errors": data["Errors"],
        "modeled_known_margin_rejections": data.get("MaxGrowthMarginRejects"),
        "sampled_equity_monte_carlo": mc,
        "mc_max_block_p95_pct": max(row["p95"] for row in mc.values()) if mc else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = [audit(run) for run in args.runs]
    result = {
        "research_mode": "RETROSPECTIVE_MODELED_NATIVE_M1",
        "benchmark_archive": "research/8962_equity_capacity_v4_20261201/FULL_B1_NATIVE_TERMINAL_RECEIPT_20261201.json",
        "rows": rows,
    }
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
