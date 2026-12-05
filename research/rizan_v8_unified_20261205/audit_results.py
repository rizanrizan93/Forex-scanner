"""Audit native receipts using both existing RIZAN Monte Carlo methods."""
import argparse
import gzip
import importlib.util
import json
import math
from pathlib import Path
import tempfile

import numpy as np
from numba import njit

from run_replay import CANONICAL, SIGNALS, V7, digest, verify

DAILY_PATH = V7 / "cp17/cp17d_daily_mc.py"
spec = importlib.util.spec_from_file_location("cp17d_daily_mc", DAILY_PATH)
daily_mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(daily_mc)


@njit
def block_geometry(returns, width):
    shape = (len(returns) - width + 1, 4)
    blocks = np.empty(shape)
    for start in range(shape[0]):
        end = hi = lo = drop = 0.
        for move in returns[start:start + width]:
            end += move
            hi = max(hi, end)
            lo = min(lo, end)
            drop = max(drop, hi - end)
        blocks[start] = (end, hi, lo, drop)
    return blocks


@njit
def drawdowns(starts, blocks, tails):
    values = np.empty(len(starts))
    for path, keys in enumerate(starts):
        end = hi = drop = 0.
        for index, start in enumerate(keys):
            net, top, bottom, inside = tails[start] if index == len(keys) - 1 else blocks[start]
            drop = max(drop, inside, hi - end - bottom)
            hi = max(hi, end + top)
            end += net
        values[path] = 1 - np.exp(-drop)
    return values


def sampled_equity(equity, cost):
    returns = np.diff(np.log(equity))
    length = len(returns)
    output = {}
    for width in (12, 24, 48, 96):
        count = math.ceil(length / width)
        blocks = block_geometry(returns, width)
        tails = block_geometry(returns, length - (count - 1) * width)
        rng = np.random.default_rng(20261205 + width + cost * 1000)
        starts = rng.integers(0, length - width + 1, size=(4000, count))
        vals = drawdowns(starts, blocks, tails)
        output[str(width)] = {
            "paths": len(vals), "p95": float(np.quantile(vals, .95) * 100),
            "p99": float(np.quantile(vals, .99) * 100), "breach60": int((vals >= .6).sum()),
        }
    return output


def native_diagnostics(data):
    metrics = data["Diagnostics"]
    asset_orders = {}
    for row in data["OrderLedger"]:
        bucket = asset_orders.setdefault(row["SymbolName"], {"orders": 0, "net_pnl": 0.})
        bucket["orders"] += 1
        bucket["net_pnl"] += row["NetProfit"]
    return {
        "maximum_simultaneous_positions": metrics["MaximumSimultaneousPositions"],
        "maximum_simultaneous_symbols": metrics["MaximumSimultaneousSymbols"],
        "maximum_gross_entry_notional_usd": metrics["MaximumGrossEntryNotionalUSD"],
        "peak_equity": metrics["PeakEquity"],
        "peak_equity_utc": metrics["PeakEquityAt"],
        "drawdown_trough_utc": metrics["MaxDDTroughAt"],
        "unrecovered_at_end": metrics["UnrecoveredAtEnd"],
        "last_order_exit": max((x["ClosingTime"] for x in data["OrderLedger"]), default=None),
        "asset_orders": asset_orders,
    }

def audit(directory, regimes):
    raw, = directory.glob("*.json.gz")
    run = json.loads((directory / "run.json").read_text())
    if int((directory / "exit_code").read_text()) != 0:
        raise ValueError(f"Non-terminal run {directory}")
    with gzip.open(raw, "rt") as handle:
        data = json.load(handle)
    summary = data["Summary"]
    native = json.loads((directory / "receipt.json.v5_gate.json").read_text())
    unified_path = directory / "receipt.json.unified.json"
    unified = json.loads(unified_path.read_text()) if unified_path.exists() else None
    if (native["Unresolved"] or summary["OpenPositions"] or data["CashFlows"]
            or (unified and unified["UnresolvedOwners"])):
        raise ValueError(f"Unresolved exposure or nonzero contributions in {directory}")

    pnl = math.fsum(row["NetProfit"] for row in data["OrderLedger"])
    residual = 100 + pnl - summary["EndingBalance"]
    if abs(residual) > max(1e-6, abs(summary["EndingBalance"]) * 1e-10):
        raise ValueError(f"Order ledger mismatch in {directory}")
    groups = {}
    for row in data["OrderLedger"]:
        symbol = row["SymbolName"]
        label = row["Label"].split("|")
        origin = label[2] if unified and label[0] == "RZSEED" else label[0]
        item = groups.setdefault(f"{symbol}/{origin}", {"orders": 0, "net_pnl": 0})
        item["orders"] += 1
        item["net_pnl"] += row["NetProfit"]
    equity = np.array([row["Equity"] for row in data["EquityCurve"]])
    if equity[0] != 100:
        equity = np.r_[100, equity]
    if equity[-1] != summary["EndingEquity"]:
        equity = np.r_[equity, summary["EndingEquity"]]
    if np.any(equity <= 0):
        raise ValueError(f"Nonpositive equity in {directory}")
    equity_mc = sampled_equity(equity, run["cost"])
    regimes_mc = daily_mc.test(raw, regimes)
    return {
        "arm": run["arm"], "cost": run["cost"], "runtime_sha256": run["runtime_sha256"],
        "profile_sha256": run["profile_sha256"], "control_variables": run["control_variables"],
        "raw_receipt_sha256": digest(raw), "ending_balance": summary["EndingBalance"],
        "actual_cutoff": summary["ActualCutoff"], "floating_dd_pct": summary["MaxEquityDDPct"],
        "margin_max_pct": summary["MaxObservedMarginPct"], "pf": summary["PF"],
        "baskets": summary["Baskets"], "avg_baskets_per_calendar_month": summary["Baskets"] / 179,
        "annual": data["Annual"], "order_groups": groups, "cash_reconciliation_residual_usd": residual,
        "target_gap_usd": 10_000_000_000 - summary["EndingBalance"], "orders": len(data["OrderLedger"]),
        "sampled_equity_mc": equity_mc, "sampled_equity_worst_p95": max(x["p95"] for x in equity_mc.values()),
        "daily_regime_mc": regimes_mc, "daily_regime_worst_p95": max(x["p95"] for x in regimes_mc.values()),
        "unified": unified, "risk_gate": native, "native_diagnostics": native_diagnostics(data),
    }


def audit_all(args):
    verify(args.inputs, CANONICAL)
    with tempfile.TemporaryDirectory() as temp:
        daily_mc.P = Path(temp)
        data = daily_mc.P / "november_research/data"
        data.mkdir(parents=True)
        (data / "corrected").symlink_to(args.inputs.resolve())
        regimes = daily_mc.regimes()
    args.output.mkdir(parents=True, exist_ok=True)
    for directory in args.runs:
        result = audit(directory, regimes)
        result.update(canonical_inputs=CANONICAL, source15_signal_hashes=SIGNALS)
        (args.output / f'{result["arm"]}_B{result["cost"]}.json').write_text(
            json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--inputs", required=True, type=Path)
    cli.add_argument("--output", required=True, type=Path)
    cli.add_argument("runs", type=Path, nargs="+")
    audit_all(cli.parse_args())
