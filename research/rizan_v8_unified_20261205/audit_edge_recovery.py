"""Compare archived controls and verified native unified ledgers."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path

CUTOFF = datetime(2026, 11, 13, 3, tzinfo=timezone.utc)
START = datetime(2012, 1, 1, tzinfo=timezone.utc)
LATE = datetime(2019, 1, 1, tzinfo=timezone.utc)
MINUTES = timedelta(minutes=1)


def read(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def event_key(order):
    label = order["Label"].split("|")
    seed = label[0] == "RZSEED"
    family = f"SOURCE15/{label[2].split(':')[0]}" if seed else label[0]
    signal_time = int(label[1]) if len(label) >= 2 and label[1].isdigit() else order["EntryTime"]
    return order["SymbolName"], order["Side"], family, signal_time


def load_native(root, directory, arm, cost):
    run_dir = root / f"{arm}-B{cost}"
    raw, = run_dir.glob("*.json.gz")
    receipt = read(directory / "receipts" / f"{arm}_B{cost}.json")
    if digest(raw) != receipt["raw_receipt_sha256"]:
        raise ValueError(f"Unverified receipt {raw}")
    with gzip.open(raw, "rt") as f:
        return json.load(f), receipt


def events(data, beginning):
    result = defaultdict(lambda: [0, 0., 0., 0.])
    for trade in data["OrderLedger"]:
        entry = datetime.fromisoformat(trade["EntryTime"])
        if entry < beginning:
            continue
        e = result[event_key(trade)]
        e[0] += 1
        e[1] += trade["NetProfit"]
        e[2] += trade["EntryPrice"] * trade["VolumeInUnits"]
        e[3] += trade["VolumeInUnits"]
    return result


def aggregate(values):
    rows = list(values)
    out = dict(events=len(rows), orders=sum(x[0] for x in rows),
               pnl_usd=math.fsum(x[1] for x in rows),
               cumulative_entry_notional_usd=math.fsum(x[2] for x in rows))
    out["pnl_divided_by_entry_notional"] = (out["pnl_usd"] / out["cumulative_entry_notional_usd"]
        if out["cumulative_entry_notional_usd"] > 0 else None)
    return out


def match(left, right, start):
    a, b = events(left, start), events(right, start)
    shared = a.keys() & b.keys()
    only_a, only_b = a.keys() - b.keys(), b.keys() - a.keys()
    result = {
        "common_in_control": aggregate(a[k] for k in sorted(shared)),
        "common_in_challenger": aggregate(b[k] for k in sorted(shared)),
        "control_only": aggregate(a[k] for k in sorted(only_a)),
        "challenger_only": aggregate(b[k] for k in sorted(only_b)),
    }
    result["common_events_with_different_volume"] = sum(abs(a[k][3] - b[k][3]) > 1e-8 for k in shared)

    # Actual control trades whose decision could have overlapped a new same-symbol position.
    add_positions = defaultdict(list)
    for trade in right["OrderLedger"]:
        if event_key(trade) in only_b:
            add_positions[trade["SymbolName"]].append(
                (datetime.fromisoformat(trade["EntryTime"]), datetime.fromisoformat(trade["ClosingTime"])))
    maybe = set()
    for trade in left["OrderLedger"]:
        key = event_key(trade)
        if key not in only_a:
            continue
        at = datetime.fromisoformat(trade["EntryTime"])
        if any(opened < at < closed for opened, closed in add_positions[key[0]]):
            maybe.add(key)
    result["control_only_overlapping_new_held_symbol"] = aggregate(a[k] for k in sorted(maybe))
    return result


def summarize(data, receipt):
    end = receipt["ending_balance"]
    end2018 = next(x["End"] for x in data["Annual"] if x["Year"] == 2018)
    obs = data["EquityCurve"]
    last = sorted({datetime.fromisoformat(t["ClosingTime"]).date() for t in data["OrderLedger"]})
    bounds = [START.date(), *last, CUTOFF.date()]
    dd_days = {datetime.fromisoformat(r["At"]).date() for r in obs
               if r["Peak"] > 0 and 1 - r["Equity"] / r["Peak"] >= .40}
    post_late = events(data, LATE)
    by_symbol = defaultdict(list)
    for key, v in post_late.items():
        by_symbol[key[0]].append(v)
    return {
        "raw_sha256": receipt["raw_receipt_sha256"],
        "ending_balance": end, "end_2018": end2018,
        "annualized_geometric": math.expm1(math.log(end / 100) / ((CUTOFF - START).days / 365.2425)),
        "late_geometric_multiplier": end / end2018,
        "late_pnl_usd": end - end2018,
        "orders_per_basket": receipt["orders"] / receipt["baskets"],
        "orders_by_symbol_after_2018": {k: aggregate(v) for k, v in sorted(by_symbol.items())},
        "annual": [[y["Year"], y["Start"], y["End"], y["Baskets"]] for y in data["Annual"]],
        "longest_calendar_gap_between_exit_days": max((b-a).days for a,b in zip(bounds,bounds[1:])),
        "observed_equity_days_dd_at_least_40": len(dd_days),
        "observed_equity_days_dd_at_least_40_without_exit": len(dd_days.difference(last)),
        "observed_dd_pctiles_are_not_reason_coded": True,
        "exposure": receipt["native_diagnostics"], "maximum_margin": receipt["margin_max_pct"],
        "risk_activity": receipt["risk_gate"], "intent_activity": receipt["unified"]["Counters"],
    }


def main(args):
    directory = Path(__file__).resolve().parent
    historic = read(directory / "CP32_COMPARATIVE_AUDIT.json")
    v4 = historic["v4_audit"]
    prior = directory.parent / "rizan_v7_20261204"
    cp13 = read(prior / "V7_CP13B_PAIRED_RECOVERY_TERMINAL_20261205.json")
    cp17 = read(prior / "V7_CP17_SOURCE15_ADAPTIVE_RISK_TERMINAL_20261205.json")
    cp17b = read(prior / "V7_CP17B_SOURCE15_ADAPTIVE_STRESS_TERMINAL_20261205.json")
    out = {
        "status": "HISTORICAL_SUMMARY_AND_NATIVE_MATCHED_DIAGNOSTIC",
        "scope": "Exact prospectively available timestamps matched among unified native variants only. Older archived receipts retained descriptive scope.",
        "limitations": [
            "Raw historical six-way matched entry and acceptance logs were unavailable in the verified archives. Historical contribution and conformed archived seed prefix are recorded without imputing missing events.",
            "A common event's dollar P&L reflects all attached orders and the realized bankroll. Unique fills and same-symbol overlaps do not identify the cause of all displacement.",
            "Calendar gaps and marked days at DD >=40% are descriptive. No historical timestamp for every veto; causal forced-inactivity days cannot be counted from terminal counters.",
            "Return divided by cumulative entry notional is a turnover-normalized proxy, not account-level or broker-certified return on margin."
        ],
        "historic": dict(v4=v4, static08=historic["static08"], uncapped40=historic["uncapped40"],
                         cp13b=cp13["results"], cp17b_normal=cp17["rows"],
                         cp17b_stress=cp17b["result"], cp17b_stress_regime=cp17b["supplementary_daily_mc"]),
        "native": {},
        "matched": {},
        "derived": {
            "v4_stress_late_multiplier": v4["balance"][1] / v4["stress_end_2018"],
            "v4_orders_per_basket": [n / b for n, b in zip(v4["orders"], v4["baskets"])],
        }
    }
    for cost in (1, 2):
        loaded = {arm: load_native(args.runs, directory, arm, cost) for arm in
                  ("rank-with-headroom", "cross-module-rank", "drawdown-headroom", "r8-qualified-rank")}
        out["native"][str(cost)] = {arm: summarize(data, summary) for arm, (data, summary) in loaded.items()}
        base = loaded["rank-with-headroom"][0]
        out["matched"][str(cost)] = {arm: {
            "full": match(base, data, START), "post_2018": match(base, data, LATE)}
            for arm, (data, _) in loaded.items() if arm != "rank-with-headroom"}
    args.out.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    main(p.parse_args())
