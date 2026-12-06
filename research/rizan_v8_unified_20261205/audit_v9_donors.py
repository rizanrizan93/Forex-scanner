"""Audit CP59 swing and CP60 SMC250 native ledgers and physical prefixes."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re

from audit_edge_recovery import START, digest
from audit_v9_growth import compare
from run_replay import V4_SWING_ARMS
from validate_native import load, prefix_equal


HERE = Path(__file__).resolve().parent
BASE = "rank-xau-downside-guard"
PREFIX = datetime(2021, 1, 1, tzinfo=timezone.utc)
FINANCIAL_PREFIX = datetime(2020, 12, 30, tzinfo=timezone.utc)


def json_read(path):
    return json.loads(path.read_text())


def terminal(runs, arm, cost):
    run = runs / f"{arm}-B{cost}"
    data, sha = load(run)
    summary = json_read(HERE/"receipts"/f"{arm}_B{cost}.json")
    profile = json_read(run/"run.json")
    if (sha != summary["raw_receipt_sha256"]
            or digest(run/"profile.json") != summary["profile_sha256"]
            or profile["runtime_sha256"] != summary["runtime_sha256"]
            or data["Summary"]["ActualCutoff"] != "2026-11-13T03:00:00Z"
            or abs(summary["cash_reconciliation_residual_usd"]) > .001
            or data["Annual"][0]["Start"] != 100 or any(a["Deposits"] for a in data["Annual"])):
        raise ValueError(f"Native provenance or wallet mismatch: {arm}, cost {cost}")
    return run, data, summary


def original_swing_family(order, summary):
    label = order["Label"].split("|")
    if order["SymbolName"] == "XAUUSD" and label[0] == "RZXRC1" and len(label) >= 3:
        return summary["unified"]["RoutedSwingBaskets"].get(label[1])
    return None


def source_activity(run, data, summary, smc):
    actual = defaultdict(list)
    for order in data["OrderLedger"]:
        if smc:
            family = "SMC250_XAU_H1_COMPRESSION" if order["Label"].startswith("RZSEED|") and order["Label"].split("|")[2].startswith("18:") else None
        else:
            family = original_swing_family(order, summary)
        if family:
            actual[family].append(order)
    fills = {}
    for family, orders in sorted(actual.items()):
        baskets = {o["Label"].split("|")[1] for o in orders}
        early = [o for o in orders if datetime.fromisoformat(o["EntryTime"]).year < 2019]
        fills[family] = {
            "first_fill_utc": min(o["EntryTime"] for o in orders),
            "baskets": len(baskets),
            "orders": len(orders),
            "net_pnl_usd": math.fsum(o["NetProfit"] for o in orders),
            "early_net_pnl_usd": math.fsum(o["NetProfit"] for o in early),
            "notional_usd": math.fsum(o["EntryPrice"] * o["VolumeInUnits"] for o in orders),
        }
    result = {"realized_fills": fills}
    if not smc:
        route_file = run/"router-audit/xau_router.json"
        trace = json_read(route_file)
        result.update(raw=len(trace), raw_before_2019=sum(r["At"][:4] < "2019" for r in trace),
                      selected=sum(r["Selected"] for r in trace),
                      selected_before_2019=sum(r["Selected"] and r["At"][:4] < "2019" for r in trace),
                      causes=dict(Counter(r["Reason"] for r in trace)),
                      prepared_native_baskets=len(summary["unified"]["RoutedSwingBaskets"]),
                      merged_noncolliding=int(re.search(r"XAU_SWING_NATIVE_NONCOLLIDING=(\d+)",
                                               (run/"native.log").read_text()).group(1)),
                      causal_router_sha256=digest(route_file))
    return result


def row(runs, arm, cost, base):
    run,data,summary = terminal(runs,arm,cost)
    names = ("ending_balance","floating_dd_pct","sampled_equity_worst_p95","daily_regime_worst_p95",
             "margin_max_pct","baskets","avg_baskets_per_calendar_month","pf","cash_reconciliation_residual_usd",
             "raw_receipt_sha256","runtime_sha256","profile_sha256","target_gap_usd")
    return {"arm":arm,"cost":cost,"receipt":f"receipts/{arm}_B{cost}.json",
            **{name:summary[name] for name in names},
            "end_2018":next(y["End"] for y in summary["annual"] if y["Year"]==2018),
            "native_last_order_exit":summary["native_diagnostics"]["last_order_exit"],
            "numeric_risk_pass":max(summary[name] for name in names[1:4]) < 60 and summary["margin_max_pct"] <= 50,
            "frequency_pass":summary["avg_baskets_per_calendar_month"] >= 15,
            "growth_vs_cp49_pct":100*(summary["ending_balance"]/base["Summary"]["EndingBalance"]-1),
            "source_attribution":source_activity(run,data,summary,arm=="v9-smc250"),
            "matched_vs_cp49":compare(base,data,START)}


def prefix_report(full, prefix):
    a, sha = load(full)
    b, pre_sha = load(prefix)
    a_trace = json_read(full/"router-audit/xau_router.json")
    b_trace = json_read(prefix/"router-audit/xau_router.json")
    before = lambda d: [r for r in d if datetime.fromisoformat(r["At"]) < PREFIX]
    expected, actual = before(a_trace), before(b_trace)
    if not expected or expected != actual:
        raise ValueError(f"Physical routing prefix mismatch: {len(expected)} vs. {len(actual)}")
    md = json_read(prefix/"run.json")
    return {"raw_router_equal_before":PREFIX.isoformat(), "router_decisions_equal":len(actual),
            "financial_equal_before":FINANCIAL_PREFIX.isoformat(),
            "financial_rows_equal":prefix_equal(a,b,FINANCIAL_PREFIX),
            "full_raw_receipt_sha256":sha,"prefix_raw_receipt_sha256":pre_sha,
            "prefix_input_sha256":md["runtime_inputs"],
            "regenerated_source15":md["regenerated_source15"]}


def write_terminal(args):
    base_by_cost = {cost:terminal(args.runs,BASE,cost)[1] for cost in (1,2)}
    arms = V4_SWING_ARMS if args.batch == "CP59" else ("v9-smc250",)
    prereg = "V9_CP59_V4_SWING_RECOVERY_PREREG.json" if args.batch == "CP59" else "V9_CP60_SMC250_DONOR_PREREG.json"
    rows = [row(args.runs,arm,cost,base_by_cost[cost]) for arm in arms for cost in (1,2)]
    result = {"status":"PAIRED_NATIVE_TERMINAL", "control":BASE,"prereg":prereg,"rows":rows}
    if args.prefix:
        full = args.runs/"v9-v4-swing-original-router-B1"
        result["physical_prefix"] = prefix_report(full, args.prefix)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("batch", choices=("CP59","CP60"))
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--prefix", type=Path)
    p.add_argument("--output", type=Path, required=True)
    write_terminal(p.parse_args())
