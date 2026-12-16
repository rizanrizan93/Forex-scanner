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
from statistics import median

from build_f4_cohort_book import timestamp
from run_f4s_full_matrix import DLL, PRICE_LOCKS, RECOVERED_LOCKS, collect, read, save, upstream_keys
from summarize_f4_pilot import compare, wallet_context


UPSTREAM_SHA = "81ee396a87cff3c6324d2f8ce92f956ae95cd863"


def audit_receipt(path, start, cutoff):
    with gzip.open(path, "rt") as stream:
        receipt = json.load(stream)
    pnl_by_origin = defaultdict(list)
    for basket in receipt["Ledger"]:
        pnl_by_origin[basket["Origin"]].append(basket["Pnl"])
    summary, seed = receipt["Summary"], receipt["SeedAudit"]
    start_at, cutoff_at = timestamp(f"{start}-01-01T00:00:00Z"), timestamp(cutoff)
    before_cutoff = all(start_at <= timestamp(trade["EntryTime"]) <= timestamp(trade["ClosingTime"]) <= cutoff_at
                        for trade in receipt["OrderLedger"])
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
        "missing_selector_evidence": None,
        "max_dd_trough_utc": receipt["Diagnostics"]["MaxDDTroughAt"],
    }


def cost_divergence(root, verified):
    pairs = []
    for (profile, cost), normal in sorted(verified.items()):
        stress = verified.get((profile, 2))
        if cost != 1 or stress is None:
            continue
        with gzip.open(root / normal["receipt_relpath"], "rt") as stream:
            normal_receipt = json.load(stream)
        with gzip.open(root / stress["receipt_relpath"], "rt") as stream:
            stress_receipt = json.load(stream)
        audit = compare(normal_receipt, stress_receipt)
        first_size_dates = [timestamp(row["EntryTime"]) for row in audit["first_intent_or_size_mismatch"]
                            if row is not None]
        first_size_at = min(first_size_dates, default=None)
        audit["prior_wallet_at_first_intent_or_size_mismatch"] = [wallet_context(r, first_size_at)
                                                                   for r in (normal_receipt, stress_receipt)]
        for wallet in (*audit["prior_wallet_at_first_intent_mismatch"],
                       *audit["prior_wallet_at_first_intent_or_size_mismatch"]):
            if wallet is not None:
                del wallet["active_mode_from_switch_log"], wallet["last_switch_at"]
        pairs.append({"profile": profile, "start": normal["start"], "end": normal["end"],
                      "scope": normal["scope"], "receipt_hashes": [normal["receipt_sha256"], stress["receipt_sha256"]],
                      **audit})
    return {"method": "Entry-time-ordered native order prefixes at 1× and 2× costs",
            "scope": "Filled order identities only. Downstream compounding and missed opportunities require separate counterfactual tests.",
            "paired_raw_comparisons": pairs}


def qualification(available):
    full = {cost: {row["start"]: row for row in available if row["window_kind"] == "FIVE_YEAR"
                   and row["cost"] == cost} for cost in (1, 2)}
    shared = full[1].keys() & full[2].keys()
    by_cost = {}
    for cost, rows in full.items():
        balances = [row["balance"] for row in rows.values()]
        by_cost[str(cost)] = {"completed_five_year_windows": len(balances),
                              "median_five_year_balance_usd": median(balances) if balances else None,
                              "worst_five_year_balance_usd": min(balances, default=None),
                              "best_five_year_balance_usd": max(balances, default=None)}
    return {"costs": by_cost, "five_year_paired_count": len(shared),
            "five_year_pairs_both_meet_growth_target": sum(
                all(full[cost][year]["passes_growth_target"] for cost in (1, 2)) for year in shared),
            "five_year_pairs_both_meet_drawdown_and_margin": sum(
                all(full[cost][year]["passes_drawdown_and_margin"] for cost in (1, 2)) for year in shared),
            "arms_dd_60_or_above": sum(row["dd"] >= 60 for row in available),
            "arms_margin_above_50": sum(row["margin"] > 50 for row in available),
            "highest_observed_dd_pct": max(row["dd"] for row in available),
            "highest_observed_margin_pct": max(row["margin"] for row in available)}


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
              "runtime_artifact": {"actions_run": 49795727090, "artifact_id": 16997113633,
                                   "zip_sha256": "e9510a41aaedeee0a0ac46bb721e17a5846d665be655b0fa7585f93462c73990"},
              "price_sha256": PRICE_LOCKS, "recovered_input_sha256": RECOVERED_LOCKS,
              "initial_actual_usd": 100, "leverage": 200, "expected_arms": len(expected),
              "completed_arms": len(available), "raw_verified_in_workspace": len(verified),
              "missing": [{"start": start, "cost": cost} for start, cost in expected if (start, cost) not in rows],
              "decision": prior["decision"], "qualification": qualification(available), "rows": available,
              "causality_scope": "Receipt clock and order timestamp checks; independent physical-prefix test not performed on F4S"}
    args.out.mkdir(parents=True, exist_ok=True)
    save(args.out / "F4S_MATRIX_RESULTS.json", output)
    save(args.out / "F4S_COST_PATH_DIVERGENCE.json", cost_divergence(args.root, verified))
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
