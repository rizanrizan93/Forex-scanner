#!/usr/bin/env python3
"""Export historical pilot metrics and bounded financial divergence evidence."""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
import gzip
import json
import math
from pathlib import Path

from build_f4_cohort_book import MODES, require, sha, timestamp

ORDER_ID = ("EntryTime", "SymbolName", "Side", "Label")
BASKET_FIELDS = ("Entry", "Exit", "Symbol", "Pnl", "BalanceAfter", "Children", "Origin")


def receipt_at(directory):
    paths = list(directory.glob("*.json.gz"))
    require(len(paths) == 1, f"expected one accepted native receipt in {directory.name}")
    path = paths[0]
    record = json.loads((directory / "accepted.json").read_text())
    require(sha(path) == record["receipt_sha256"], f"{path.name}: receipt hash")
    with gzip.open(path, "rt") as stream:
        return record, json.load(stream)


def metrics(record, receipt, start, variant, initial, cost):
    s = receipt["Summary"]
    selector = receipt.get("CP220F", {})
    end = timestamp(s["ActualCutoff"])
    years = (end - timestamp(f"{start}-01-01T00:00:00Z")).total_seconds() / (86400 * 365.2425)
    require(initial == s["TotalContributions"] and not receipt["CashFlows"], "cash contribution")
    pnl = sum(x["NetProfit"] for x in receipt["OrderLedger"])
    return {
        "start": start, "cutoff_utc": s["ActualCutoff"], "variant": variant,
        "initial_usd": initial, "cost_multiple": cost, "ending_balance_usd": s["EndingBalance"],
        "geometric_annual_rate_pct": 100 * math.expm1(math.log(s["EndingBalance"] / initial) / years),
        "floating_dd_pct": s["MaxEquityDDPct"], "max_margin_pct": s["MaxObservedMarginPct"],
        "baskets": s["Baskets"], "baskets_per_month": s["Baskets"] / (years * 12),
        "orders": s["Orders"], "evaluations": selector.get("Evaluations", 0),
        "missing_evidence": selector.get("Missing", 0), "switches": len(selector.get("Switches", [])),
        "ledger_residual_usd": abs(initial + sum(x["Pnl"] for x in receipt["Ledger"]) - s["EndingBalance"]),
        "order_ledger_residual_usd": abs(initial + pnl - s["EndingBalance"]),
        "receipt_sha256": record["receipt_sha256"],
    }


def divergence(left, right, identity):
    count = 0
    for a, b in zip(left, right):
        if any(a[k] != b[k] for k in identity):
            break
        count += 1
    return count, left[count] if count < len(left) else None, right[count] if count < len(right) else None


def financial_order(row):
    if row is None:
        return None
    return {k: row[k] for k in (*ORDER_ID, "ClosingTime", "VolumeInUnits", "GrossProfit",
                                "Commissions", "Swap", "NetProfit")}


def wallet_context(receipt, when):
    if when is None:
        return None
    cash = [r for r in receipt["CashLedger"] if timestamp(r["At"]) < when]
    equity = [r for r in receipt["EquityCurve"] if timestamp(r["At"]) < when]
    switches = [r for r in receipt["CP220F"]["Switches"] if timestamp(r["At"]) <= when]
    return {
        "prior_balance": cash[-1]["Balance"] if cash else receipt["Summary"]["TotalContributions"],
        "prior_equity": equity[-1]["Equity"] if equity else None,
        "prior_equity_at": equity[-1]["At"] if equity else None,
        "active_mode_from_switch_log": switches[-1]["To"] if switches else "I",
        "last_switch_at": switches[-1]["At"] if switches else None,
    }


def compare(left, right, start_at=None):
    def in_scope(when):
        return start_at is None or timestamp(when) >= start_at

    a = sorted((o for o in left["OrderLedger"] if in_scope(o["EntryTime"])),
               key=lambda o: timestamp(o["EntryTime"]))
    b = sorted((o for o in right["OrderLedger"] if in_scope(o["EntryTime"])),
               key=lambda o: timestamp(o["EntryTime"]))
    economic = (*ORDER_ID, "ClosingTime", "VolumeInUnits", "EntryPrice", "ExitPrice",
                "GrossProfit", "Commissions", "Swap", "NetProfit")
    shared, first_a, first_b = divergence(a, b, economic)
    intents, intent_a, intent_b = divergence(a, b, ORDER_ID)
    size, size_a, size_b = divergence(a, b, (*ORDER_ID, "VolumeInUnits"))
    dates = [timestamp(r["EntryTime"]) for r in (intent_a, intent_b) if r is not None]
    at = min(dates) if dates else None
    basket_common, basket_a, basket_b = divergence(
        [o for o in left["Ledger"] if in_scope(o["Entry"])],
        [o for o in right["Ledger"] if in_scope(o["Entry"])],
        BASKET_FIELDS,
    )
    return {
        "identical_financial_order_prefix": shared,
        "first_financial_order": [financial_order(first_a), financial_order(first_b)],
        "identical_intent_prefix": intents,
        "first_intent_mismatch": [financial_order(intent_a), financial_order(intent_b)],
        "prior_wallet_at_first_intent_mismatch": [wallet_context(left, at), wallet_context(right, at)],
        "identical_intent_and_volume_prefix": size,
        "first_intent_or_size_mismatch": [financial_order(size_a), financial_order(size_b)],
        "identical_basket_prefix": basket_common, "first_basket_mismatch": [basket_a, basket_b],
        "first_matched_order_net_pnl_decomposition": {
            "net_pnl_change": first_b["NetProfit"] - first_a["NetProfit"],
            "embedded_charges_excluding_swap_change": (
                first_b["NetProfit"] - first_b["GrossProfit"] - first_b["Swap"]
                - (first_a["NetProfit"] - first_a["GrossProfit"] - first_a["Swap"])
            ),
            "reported_commission_field_change": first_b["Commissions"] - first_a["Commissions"],
            "swap_change": first_b["Swap"] - first_a["Swap"],
            "gross_execution_change": first_b["GrossProfit"] - first_a["GrossProfit"],
        } if first_a and first_b and all(first_a[k] == first_b[k] for k in (*ORDER_ID, "VolumeInUnits")) else None,
    }


def audits(receipt):
    s = receipt["Summary"]
    selector = receipt["CP220F"]
    marks = [timestamp(score["Known"]) < timestamp(row["At"]).replace(hour=0, minute=0, second=0, microsecond=0)
             for row in selector["Switches"] for score in row["Evidence"]]
    require(all(marks), "switch consumed non-prior evidence")
    switch_times = [timestamp(x["At"]) for x in selector["Switches"]]
    active_modes = ["I", *(x["To"] for x in selector["Switches"])]
    contexts = defaultdict(lambda: {"baskets": 0, "realized_pnl_usd": 0.})
    for basket in receipt["Ledger"]:
        active = active_modes[bisect_right(switch_times, timestamp(basket["Entry"]))]
        contexts[active]["baskets"] += 1
        contexts[active]["realized_pnl_usd"] += basket["Pnl"]
    return {
        "selector": selector,
        "checked_switch_evidence_timestamps": len(marks),
        "causality_scope": "executed switch evidence strictly before UTC decision day; physical-prefix test separate",
        "baskets_by_origin": dict(Counter(x["Origin"] for x in receipt["Ledger"])),
        "contribution_by_active_mode_at_entry": dict(contexts),
        "contribution_scope": "actual unified-wallet baskets grouped by active selection; isolated donor contribution remains unmeasured",
        "assets": {symbol: s[f"{symbol}Baskets"] for symbol in ("Xau", "Eur", "Btc")},
        "observed_rejections": {
            "seed_minimum_lot": receipt["SeedAudit"]["UnaffordableMinLot"],
            "addon_minimum_lot": receipt["AddonAudit"]["UnaffordableMinLot"],
            "margin_or_budget": s["PortfolioBudgetBlocks"],
            "rejected_fills": s["RejectedFillBaskets"],
            "slot_guard": receipt["ResearchAdmissionAudit"]["SlotBlocks"],
            "halt_guard": receipt["ResearchAdmissionAudit"]["HaltBlocks"],
            "selector_reasons": selector.get("RejectionReasons", {}),
        },
        "risk": {"within_dd": s["MaxEquityDDPct"] < 60, "within_margin": s["MaxObservedMarginPct"] <= 50},
        "dd_trough_at": receipt["Diagnostics"]["MaxDDTroughAt"],
    }


def main(native, adaptive, out):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    by_variant = {}
    detail = {}
    for year in (2023, 2024):
        for capital in (100, 500, 2500):
            for mode in MODES:
                for cost in (1, 2):
                    directory = native / f"Y{year}_C{capital}" / mode / str(cost)
                    if (directory / "accepted.json").exists():
                        record, r = receipt_at(directory)
                        rows.append(metrics(record, r, year, f"reference_{mode}", capital, cost))
        directory = adaptive / str(year)
        if not directory.exists():
            continue
        for variant in sorted(d for d in directory.iterdir() if d.is_dir()):
            for cost in (1, 2):
                arm = variant / str(cost)
                if not (arm / "accepted.json").exists():
                    continue
                record, r = receipt_at(arm)
                row = metrics(record, r, year, variant.name, 100, cost)
                rows.append(row)
                by_variant[year, variant.name, cost] = row, r
                detail[f"{year}/{variant.name}/{cost}"] = audits(r)
    require(rows, "no accepted historical receipts")
    fields = list(rows[0]) + ["cost_retention_pct"]
    index = {(r["start"], r["variant"], r["initial_usd"], r["cost_multiple"]): r for r in rows}
    for r in rows:
        key = (r["start"], r["variant"], r["initial_usd"])
        if r["cost_multiple"] == 2 and (*key, 1) in index:
            r["cost_retention_pct"] = 100 * r["ending_balance_usd"] / index[(*key, 1)]["ending_balance_usd"]
    with (out / "PILOT_METRICS.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    comparison = {}
    for (year, name, cost), (_, r) in by_variant.items():
        base = (year, "F3_CONTROL", cost)
        if name not in ("F3_CONTROL", "FROZEN_F3") and base in by_variant:
            comparison[f"{year}/{name}/{cost}/versus_control"] = compare(by_variant[base][1], r)
        if cost == 2 and (year, name, 1) in by_variant:
            comparison[f"{year}/{name}/cost_1x_versus_2x"] = compare(by_variant[year, name, 1][1], r)
    for cost in (1, 2):
        a, b = (2023, "F3_CONTROL", cost), (2024, "F3_CONTROL", cost)
        if a in by_variant and b in by_variant:
            left, right = by_variant[a][1], by_variant[b][1]
            aligned_start = timestamp("2024-01-01T00:00:00Z")
            comparison[f"controlled_2023_versus_2024/{cost}"] = {
                "aligned_from": aligned_start.isoformat(),
                "wallet_at_aligned_start": [wallet_context(left, aligned_start),
                                            wallet_context(right, aligned_start)],
                "first_aligned_divergence": compare(left, right, start_at=aligned_start),
            }
    (out / "SELECTOR_AND_RISK_AUDIT.json").write_text(json.dumps(detail, indent=2) + "\n")
    (out / "FIRST_DIVERGENCE_AUDIT.json").write_text(json.dumps(comparison, indent=2) + "\n")
    print(f"{len(rows)} accepted historical receipts, {len(comparison)} divergence comparisons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("native", "adaptive", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    main(args.native, args.adaptive, args.out)
