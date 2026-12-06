"""Attribute CP17B growth using actual native basket and order ledgers."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path

from run_replay import CANONICAL, CP17B_LEGACY_PROFILE, HERE, V7, digest
from validate_native import load

CUTOFF = "2026-11-13T03:00:00Z"
PREREG = "V9_CP76_CP17B_NATIVE_BUDGET_PREREG.json"
CONTROL = "v9-cp17b-donor"


def read(path):
    return json.loads(path.read_text())


def calendar_window(native, late):
    annual = [row for row in native["Annual"] if (row["Year"] >= 2019) == late]
    settled = [row for row in native["Ledger"] if (row["Exit"][:4] >= "2019") == late]
    groups = defaultdict(list)
    for basket in settled:
        groups[f'{basket["Symbol"]}/{basket.get("Origin", "UNLABELED")}'].append(basket)
    sleeves = {}
    for key, trades in sorted(groups.items()):
        profits = [r["Pnl"] for r in trades]
        net = math.fsum(profits)
        gains = math.fsum(p for p in profits if p > 0)
        losses = -math.fsum(p for p in profits if p < 0)
        sleeves[key] = {
            "baskets": len(trades), "net_usd": net,
            "pf": gains / losses if losses else None,
            "profit_pct_of_window_opening_balance": 100 * net / annual[0]["Start"],
            "accepted_children": sum(r.get("AcceptedChildren", r["Children"]) for r in trades),
        }
    return {
        "start_usd": annual[0]["Start"], "end_usd": annual[-1]["End"],
        "growth_multiple": annual[-1]["End"] / annual[0]["Start"],
        "baskets": len(settled), "sleeves": sleeves,
    }


def entry_events(native):
    return Counter((r["Symbol"], r["Entry"][:16]) for r in native["Ledger"]
                   if r["Entry"][:4] >= "2019" and r.get("Origin") != "SEED")


def verify_wallet(native, raw_hash, record):
    annual = native["Annual"]
    if (native["Summary"]["ActualCutoff"] != CUTOFF or native["CashFlows"] or
        [r["Year"] for r in annual] != list(range(2012, 2027)) or
        annual[0]["Start"] != 100 or any(r["Deposits"] for r in annual) or
        record["raw_receipt_sha256"] != raw_hash or
        abs(record["cash_reconciliation_residual_usd"]) > 1e-6):
        raise ValueError("Native ledger or continuous wallet does not match")


def row(native, record):
    risk = record["risk_gate"]
    diagnostics = record["native_diagnostics"]
    keys = ("arm", "cost", "ending_balance", "floating_dd_pct", "margin_max_pct", "pf", "baskets",
            "avg_baskets_per_calendar_month", "sampled_equity_worst_p95", "daily_regime_worst_p95",
            "raw_receipt_sha256", "runtime_sha256", "profile_sha256", "cash_reconciliation_residual_usd")
    late_days = {r["At"][:10]: r for r in native["EquityCurve"] if r["At"][:4] >= "2019"}
    return dict(
        {k: record[k] for k in keys},
        receipt=f'receipts/{record["arm"]}_B{record["cost"]}.json',
        annual_balance={str(r["Year"]): r["End"] for r in native["Annual"]},
        end_2018=native["Annual"][6]["End"],
        early=calendar_window(native, False), late=calendar_window(native, True),
        peak_equity=diagnostics["peak_equity"], last_exit=diagnostics["last_order_exit"],
        headroom_to_45_pct_at_end_usd=record["ending_balance"] - .55 * diagnostics["peak_equity"],
        late_observed_equity_days=len(late_days),
        late_days_closed_at_dd_40_pct_or_more=sum(r["Equity"] <= .60 * r["Peak"]
                                                 for r in late_days.values()),
        max_positions=diagnostics["maximum_simultaneous_positions"], denials=risk["denied"],
        budget_calls=risk.get("cp17bNativeBudgetCalls", 0),
        downside_reductions=risk.get("unifiedXauDownsideReductions", 0),
        gates={
            "floating_dd": record["floating_dd_pct"] < 60,
            "margin": record["margin_max_pct"] <= 50,
            "sampled_mc": record["sampled_equity_worst_p95"] < 60,
            "regime_mc": record["daily_regime_worst_p95"] < 60,
            "frequency": record["avg_baskets_per_calendar_month"] >= 15,
        })


def main():
    parser = argparse.ArgumentParser()
    for name in ("legacy", "runs", "control-runs", "receipts", "runtime", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    archived = read(V7 / "V7_CP17_SOURCE15_ADAPTIVE_RISK_TERMINAL_20261205.json")
    published = {r["cost"]: r for r in archived["rows"] if r["arm"] == "SOURCE15_ADAPT"}
    actual, base, candidates = [], [], []
    compiled = digest(args.runtime)
    for cost in (1, 2):
        legacy_dir = args.legacy / f"B{cost}"
        legacy, legacy_sha = load(legacy_dir)
        legacy_record = read(args.receipts / f"legacy-cp17b-adaptive_B{cost}.json")
        verify_wallet(legacy, legacy_sha, legacy_record)
        if legacy_record["profile_sha256"] != CP17B_LEGACY_PROFILE:
            raise ValueError("Wrong legacy CP17B profile")
        legacy_row = row(legacy, legacy_record)
        ref = published[cost]
        legacy_row["archived_financial_parity"] = (
            math.isclose(legacy_row["ending_balance"], ref["balance"], abs_tol=1e-6, rel_tol=0) and
            math.isclose(legacy_row["end_2018"], ref["year2018"], abs_tol=1e-6, rel_tol=0) and
            legacy_row["baskets"] == ref["baskets"])
        legacy_row["archived_raw_byte_parity"] = legacy_sha == ref["receipt"]
        legacy_row["archived_end"] = ref["balance"]
        legacy_row["archived_sha256"] = ref["receipt"]
        actual.append(legacy_row)

        control, control_sha = load(args.control_runs / f"{CONTROL}-B{cost}")
        control_record = read(HERE / f"receipts/{CONTROL}_B{cost}.json")
        verify_wallet(control, control_sha, control_record)
        if cost == 1:
            disabled, disabled_sha = load(args.runs / "control-B1")
            if disabled != control or disabled_sha != control_sha:
                raise ValueError("Disabled modifier changed the frozen control")
        control_row = row(control, control_record)
        reference_events = entry_events(legacy)
        control_events = entry_events(control)
        control_row["late_native_entry_minutes_vs_reproduced_legacy"] = {
            "legacy": sum(reference_events.values()), "unified": sum(control_events.values()),
            "matching_symbol_and_minute": sum((reference_events & control_events).values()),
        }
        base.append(control_row)

        for mode in ("headroom", "full"):
            folder = args.runs / f"{mode}-B{cost}"
            native, sha = load(folder)
            run = read(folder / "run.json")
            expected = f"v9-cp17b-budget-{mode}"
            record = read(args.receipts / f"{expected}_B{cost}.json")
            verify_wallet(native, sha, record)
            if (record["runtime_sha256"] != compiled or run["runtime_inputs"] != CANONICAL or
                run.get("base_arm") != CONTROL or run["arm"] != expected or run["cost"] != cost or
                record["profile_sha256"] != control_record["profile_sha256"] or
                record["risk_gate"].get("cp17bNativeBudget") != mode):
                raise ValueError(f"Wrong challenger runtime or controls in {folder}")
            entry = row(native, record)
            if not entry["budget_calls"] or (mode == "full" and entry["downside_reductions"]):
                raise ValueError(f"Budget intervention did not reach the native authority in {folder}")
            entry["vs_donor_control_pct"] = 100 * (entry["ending_balance"] / control_row["ending_balance"] - 1)
            candidates.append(entry)

    eligible = [mode for mode in ("headroom", "full")
                if all(r["vs_donor_control_pct"] > 0 and all(r["gates"].values())
                       for r in candidates if r["arm"] == f"v9-cp17b-budget-{mode}")]
    report = {
        "status": "PAIRED_ELIGIBLE_FOR_FOLLOW_UP" if eligible else "PAIRED_NATIVE_TERMINAL_NO_PROMOTION",
        "prereg": PREREG, "cutoff": CUTOFF, "canonical_inputs": CANONICAL,
        "disabled_control_raw_exact": True, "historical_legacy": actual,
        "unified_control": base, "rows": candidates, "eligible": eligible,
        "attribution_scope": "Historical versus unified traces compare entire policies. Symbol and minute overlap is descriptive. Only same-base challengers isolate sizing changes.",
    }
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
