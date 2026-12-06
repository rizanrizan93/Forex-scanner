"""Match native XAU basket ownership to the CP78 decision and allocation trace."""
import argparse
from collections import defaultdict
from datetime import date, datetime
import json
from math import fsum
from pathlib import Path
from statistics import median

from audit_cp17b_recovery import HERE, read, verify_wallet
from run_replay import CANONICAL, digest
from validate_native import load

CONTROL = "v9-cp17b-donor"
LATE_START_TICKS = (date(2019, 1, 1) - date(1, 1, 1)).days * 864_000_000_000


def filled_baskets(native):
    baskets = defaultdict(list)
    for order in native["OrderLedger"]:
        if order["SymbolName"] == "XAUUSD" and order["Label"].startswith("RZXRC1|"):
            ticks = int(order["Label"].split("|")[1])
            baskets[(ticks, 1 if order["Side"] == "Buy" else -1)].append(order)
    return baskets


def outcome(key, signals, decisions, unified):
    ticks, side = key
    signal = signals.get(str(ticks))
    if signal is None:
        return "source-not-generated", None
    if signal["Side"] != side:
        return "source-opposite-side", None
    decision = decisions.get(str(ticks))
    if decision is None:
        return "signal-outside-visited-clock", None
    if decision["Stage"] != "proposed":
        return decision["Stage"], decision
    if decision["Allocation"] != "prepared":
        return decision["Allocation"] or "allocation-not-recorded", decision
    return ("matched-fill" if key in unified else "prepared-no-fill"), decision


def attribution(legacy, unified, trace, late):
    groups = defaultdict(list)
    legacy_count = 0
    for key, orders in legacy.items():
        if (key[0] >= LATE_START_TICKS) != late:
            continue
        legacy_count += 1
        stage, decision = outcome(key, trace["Signals"], trace["Decisions"], unified)
        first = min(orders, key=lambda order: order["EntryTime"])
        groups[stage].append((key, first["VolumeInUnits"], fsum(o["NetProfit"] for o in orders), decision))
    result = {}
    for stage, values in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        snapshots = [decision for _, _, _, decision in values if decision is not None]
        matched_volume = [min(unified[key], key=lambda o: o["EntryTime"])["VolumeInUnits"]
                          for key, _, _, _ in values if key in unified]
        result[stage] = {
            "legacy_filled_baskets": len(values),
            "legacy_realized_pnl_usd": fsum(v[2] for v in values),
            "legacy_median_first_volume": median(v[1] for v in values),
            "matched_unified_median_first_volume": median(matched_volume) if matched_volume else None,
            "unified_median_equity_at_decision": median(x["Equity"] for x in snapshots) if snapshots else None,
            "unified_median_initial_volume_requested": median(x["RequestedUnits"] for x in snapshots) if snapshots else None,
            "unified_median_initial_volume_approved": median(x["ApprovedUnits"] for x in snapshots) if snapshots else None,
        }
    if "allocation-not-recorded" in result:
        raise ValueError("A proposed XAU intent is missing its allocation outcome")
    return {
        "legacy_filled_baskets": legacy_count,
        "unified_filled_baskets": sum((key[0] >= LATE_START_TICKS) == late for key in unified),
        "first_blocking_stage": result,
    }


def growth(native):
    years = native["Annual"]
    flat = longest_flat = 0
    for year in years:
        flat = flat + 1 if year["End"] <= year["Start"] else 0
        longest_flat = max(longest_flat, flat)
    exits = sorted(datetime.fromisoformat(r["Exit"]) for r in native["Ledger"])
    cutoff = datetime.fromisoformat(native["Summary"]["ActualCutoff"])
    active_period = [datetime.fromisoformat("2012-01-01T00:00:00Z"), *exits, cutoff]
    return {
        "annual_close_usd": {r["Year"]: r["End"] for r in years},
        "annual_return_pct": {r["Year"]: 100 * (r["End"] / r["Start"] - 1) for r in years},
        "end_2018_usd": years[6]["End"],
        "end_2026_usd": years[-1]["End"],
        "growth_multiple_through_2018": years[6]["End"] / 100,
        "growth_multiple_after_2018": years[-1]["End"] / years[6]["End"],
        "nonpositive_years": sum(r["End"] <= r["Start"] for r in years),
        "longest_run_nonpositive_years": longest_flat,
        "longest_observed_underwater_days": native["Diagnostics"]["LongestObservedUnderwaterDays"],
        "longest_days_without_basket_close": max((b - a).total_seconds() / 86400
                                                   for a, b in zip(active_period, active_period[1:])),
    }


def main():
    parser = argparse.ArgumentParser()
    for name in ("legacy", "traces", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    archived = read(HERE / "V9_CP76_CP17B_NATIVE_BUDGET_TERMINAL.json")["historical_legacy"]
    results = []
    for cost in (1, 2):
        old, old_hash = load(args.legacy / f"B{cost}")
        unified_dir = args.traces / f"B{cost}"
        native, native_hash = load(unified_dir)
        run = read(unified_dir / "run.json")
        trace_path = unified_dir / "receipt.json.cp78_xau.json"
        trace = read(trace_path)
        control = read(HERE / f"receipts/{CONTROL}_B{cost}.json")
        verify_wallet(old, old_hash, archived[cost - 1])
        verify_wallet(native, native_hash, control)
        if (run["runtime_inputs"] != CANONICAL or run["arm"] != CONTROL or run["cost"] != cost or
            run["control_variables"].get("RESEARCH_CP78_XAU_TRACE") != "1" or
            not trace["Signals"] or not trace["Decisions"]):
            raise ValueError(f"Wrong CP78 native provenance for cost {cost}")
        old_fills, fills = filled_baskets(old), filled_baskets(native)
        results.append(dict(
            cost=cost, legacy_raw_sha256=old_hash, traced_control_raw_sha256=native_hash,
            trace_sha256=digest(trace_path), runtime_sha256=run["runtime_sha256"],
            evaluated_source_signals=len(trace["Decisions"]), total_source_signals=len(trace["Signals"]),
            legacy_growth=growth(old), unified_growth=growth(native),
            through_2018=attribution(old_fills, fills, trace, False),
            after_2018=attribution(old_fills, fills, trace, True),
        ))
    args.output.write_text(json.dumps({
        "status": "PAIRED_NATIVE_MATCHED_ATTRIBUTION_COMPLETE",
        "prereg": "V9_CP78_XAU_MATCHED_ROUTING_PREREG.json",
        "canonical_inputs": CANONICAL,
        "financial_change": False,
        "notes": "Raw financial control SHA and legacy raw SHA are exact matches. Historical P&L per blocking stage is descriptive, not a counterfactual estimate or causal admission input. 2026 ends at the canonical cutoff.",
        "rows": results,
    }, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
