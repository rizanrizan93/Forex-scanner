#!/usr/bin/env python3
"""Combine hash-verified new F4S receipts with the frozen upstream rows."""

import argparse
from collections import defaultdict
import csv
from datetime import datetime
import gzip
import json
import math
from pathlib import Path

from run_f4s_full_matrix import DLL, collect, read, save, upstream_keys


UPSTREAM_SHA = "81ee396a87cff3c6324d2f8ce92f956ae95cd863"


def audit_receipt(path, start, cutoff):
    with gzip.open(path, "rt") as stream:
        receipt = json.load(stream)
    pnl_by_origin = defaultdict(list)
    for basket in receipt["Ledger"]:
        pnl_by_origin[basket["Origin"]].append(basket["Pnl"])
    summary, seed = receipt["Summary"], receipt["SeedAudit"]
    before_cutoff = all(
        f"{start}-01-01T00:00:00" <= trade["EntryTime"][:19] <= trade["ClosingTime"][:19] <= cutoff[:19]
        for trade in receipt["OrderLedger"]
    )
    return {
        "pnl_by_basket_origin": {name: {"baskets": len(values), "net_pnl_usd": math.fsum(values)}
                                 for name, values in sorted(pnl_by_origin.items())},
        "recorded_blocks": {
            "portfolio_budget": summary["PortfolioBudgetBlocks"],
            "seed_recovery_budget": seed["RecoveryBudgetBlocks"],
            "seed_recovery_goal": seed["RecoveryGoalBlocks"],
            "seed_unaffordable_minimum_lot": seed["UnaffordableMinLot"],
            "rejected_fill_baskets": summary["RejectedFillBaskets"],
        },
        "order_timestamps_inside_window": before_cutoff,
        "replay_clock_monotonic": summary["ClockMonotonic"],
        "switches": len(receipt["CP220F"]["Switches"]),
        "adaptive_selector_enabled": receipt["CP220F"]["Enabled"],
        "max_dd_trough_utc": receipt["Diagnostics"]["MaxDDTroughAt"],
    }


def summarize(args):
    upstream_keys(args.upstream)
    prior = read(args.upstream)

    verified = collect(args.root, args.recovered)
    rows = {}
    for row in prior["rows"]:
        year, cost = row["start"], row["cost"]
        rows[year, cost] = {**row, "scope": "ROLLING", "evidence": "FROZEN_GITHUB_TERMINAL_SUMMARY"}

    for receipt in verified.values():
        scope = receipt["scope"]
        key = (receipt["start"] if scope == "ROLLING" else "continuous", receipt["cost"])
        if key in rows and rows[key]["receipt_sha256"] != receipt["receipt_sha256"]:
            raise ValueError(f"Conflicting receipt identity: {key}")
        exported = {k: v for k, v in receipt.items() if k != "receipt_relpath"}
        exported["diagnostics"] = audit_receipt(args.root / receipt["receipt_relpath"],
                                                receipt["start"], receipt["actual_cutoff"])
        rows[key] = {**exported, "evidence": "LOCAL_RAW_TERMINAL_SHA256_VERIFIED"}

    expected = [(start, cost) for start in [*range(2012, 2027), "continuous"] for cost in (1, 2)]
    available = []
    for start, cost in expected:
        row = rows.get((start, cost))
        if row is None:
            continue
        born = datetime(row["start"], 1, 1)
        end = datetime.fromisoformat(row["actual_cutoff"].rstrip("Z"))
        years = (end - born).total_seconds() / (365.25 * 86400)
        balance, dd, margin = row["balance"], row["dd"], row["margin"]
        full_five = row["scope"] == "ROLLING" and row["start"] < 2022
        kind = "CONTINUOUS" if start == "continuous" else ("FIVE_YEAR" if full_five else "PARTIAL")
        target = 10_000_000_000 if start == "continuous" else (1_000_000 if full_five else None)
        available.append({**row, "window_kind": kind, "growth_multiple": balance / 100,
                          "annualized_geometric_growth": (balance / 100) ** (1 / years) - 1
                          if balance >= 0 else None,
                          "baskets_per_month": row["baskets"] / (12 * years),
                          "cost_retention": balance / rows[start, 1]["balance"]
                          if cost == 2 and (start, 1) in rows and rows[start, 1]["balance"] > 0 else None,
                          "passes_drawdown_and_margin": dd < 60 and margin <= 50,
                          "growth_target_usd": target, "passes_growth_target":
                          None if target is None else balance >= target})

    output = {"candidate": "CP220F4S Growth-All with residual CP117 seed",
              "runtime_dll_sha256": DLL, "prior_checkpoint": UPSTREAM_SHA,
              "initial_actual_usd": 100, "leverage": 200, "expected_arms": len(expected),
              "completed_arms": len(available), "raw_verified_in_workspace": len(verified),
              "missing": [{"start": start, "cost": cost} for start, cost in expected if (start, cost) not in rows],
              "decision": prior["decision"], "rows": available,
              "causality_scope": "Receipt clock and order timestamp checks; independent physical-prefix test not performed on F4S"}
    args.out.mkdir(parents=True, exist_ok=True)
    save(args.out / "F4S_MATRIX_RESULTS.json", output)
    columns = ("start", "end", "window_kind", "cost", "balance", "dd", "margin", "growth_multiple",
               "annualized_geometric_growth", "baskets", "baskets_per_month", "cost_retention",
               "passes_drawdown_and_margin", "passes_growth_target", "evidence", "receipt_sha256")
    with (args.out / "F4S_ROLLING_BALANCES_2012_2026.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(available)
    print(f"{len(available)}/{len(expected)} terminal arms ({len(verified)} local raw receipts validated)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("root", "recovered", "upstream", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    summarize(parser.parse_args())
