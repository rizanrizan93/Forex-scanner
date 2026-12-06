"""Audit CP59 swing and CP60 SMC250 native ledgers and physical prefixes."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from audit_edge_recovery import START, digest
from audit_v9_growth import compare
from run_replay import V4_SWING_ARMS, XAU_RECOVERY_ARMS
from validate_native import load, prefix_equal


HERE = Path(__file__).resolve().parent
BASE = "rank-xau-downside-guard"
V4_CALENDAR_FREE = "v9-v4-swing-calendar-free"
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
        bounds = [(datetime.fromisoformat(o["EntryTime"]),datetime.fromisoformat(o["ClosingTime"]))
                  for o in orders]
        fills[family] = {
            "first_fill_utc": min(o["EntryTime"] for o in orders),
            "baskets": len(baskets),
            "orders": len(orders),
            "net_pnl_usd": math.fsum(o["NetProfit"] for o in orders),
            "early_net_pnl_usd": math.fsum(o["NetProfit"] for o in early),
            "held_past_original_daily_cutoff_orders":sum(
                closing > entry.replace(hour=19,minute=59,second=0,microsecond=0)
                for entry,closing in bounds),
            "different_entry_exit_utc_day_orders":sum(
                closing.date()!=entry.date() for entry,closing in bounds),
            "max_holding_minutes":max((closing-entry).total_seconds()/60 for entry,closing in bounds),
            "swap_usd":math.fsum(o.get("Swap",0) for o in orders),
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
        if summary["arm"] == XAU_RECOVERY_ARMS[1]:
            raw = re.search(r"XAU_H1_DISPLACEMENT_ALL=(\d+) PRE2019=(\d+)",(run/"native.log").read_text())
            if raw is None:
                raise ValueError("Missing H1 displacement telemetry")
            result["h1_displacement"] = {"raw":int(raw[1]),"raw_before_2019":int(raw[2])}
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


def historical_r12():
    pin = "c2471333ded56e00007ae3ac83624a82cb77afe8"
    file = "research/r1_r66_native_recovery_20261129/smc250_r12_cost1_verified.json.gz"
    blob = subprocess.check_output(["git","-C",str(HERE),"show",f"{pin}:{file}"])
    sha = hashlib.sha256(blob).hexdigest()
    if sha != "d32217e1b61e26760ade79c69655bc22a359ca8cb383e078d2b21df0e84fb270":
        raise ValueError("Historical SMC250/R12 evidence hash mismatch")
    data = json.loads(gzip.decompress(blob))
    grouped = defaultdict(list)
    for item in data["ledger"]:
        grouped[f'{item["Symbol"]}/{item["Origin"]}'].append(item)
    contribution = {name: {"baskets":len(rows), "net_pnl_usd":math.fsum(r["Pnl"] for r in rows),
                           "virtual_children":sum(r["AcceptedChildren"] for r in rows)}
                    for name,rows in sorted(grouped.items())}
    summary = data["summary"]
    if abs(math.fsum(v["net_pnl_usd"] for v in contribution.values()) - summary["TradingPnl"]) > .001:
        raise ValueError("Historical ledger reconciliation failed")
    return {"scope":"Archived normal-cost model with historical handoff and recorded limit breaches",
            "source_commit":pin,"path":file,"archive_sha256":sha,
            "handoff_balance":data["seed_audit"]["GraduationBalance"],
            "handoff_at":data["seed_audit"]["GraduatedUtc"],
            "ending_balance":summary["EndingBalance"],"max_margin_pct":summary["MaxObservedMarginPct"],
            "baskets_per_month":data["monthly_mean"],
            "xau_native_pnl_fraction":contribution["XAUUSD/GUARD47"]["net_pnl_usd"]/summary["TradingPnl"],
            "annual":[{"year":r["Year"],"ending_balance":r["End"],"baskets":r["Baskets"]} for r in data["annual"]],
            "by_symbol_and_origin":contribution}


def write_terminal(args):
    if args.batch == "R12_HISTORY":
        result = historical_r12()
    else:
        result = native_terminal(args)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


def native_terminal(args):
    arms, prereg = {
       "CP59": (V4_SWING_ARMS,"V9_CP59_V4_SWING_RECOVERY_PREREG.json"),
       "CP60": (("v9-smc250",),"V9_CP60_SMC250_DONOR_PREREG.json"),
       "CP61": (("v9-r12-growth",),"V9_CP61_R12_COMPOUNDING_PREREG.json"),
       "CP62": ((XAU_RECOVERY_ARMS[0],),"V9_CP62_XAU_SWING_HOLD_PREREG.json"),
       "CP63": ((XAU_RECOVERY_ARMS[1],),"V9_CP63_XAU_DISPLACEMENT_PREREG.json"),
       "CP65": (("v9-xau-d1-756-regime",),"V9_CP65_XAU_D1_756_REGIME_PREREG.json")
    }[args.batch]
    base_by_cost = {cost:terminal(args.runs,BASE,cost)[1] for cost in (1,2)}
    rows = [row(args.runs,arm,cost,base_by_cost[cost]) for arm in arms for cost in (1,2)]
    result = {"status":"PAIRED_NATIVE_TERMINAL","control":BASE,"prereg":prereg,"rows":rows}
    if args.batch in ("CP61","CP62","CP63","CP65"):
        result["causal_calendar_free_control"] = V4_CALENDAR_FREE
        for item in rows:
            cost = item["cost"]
            control = terminal(args.runs,V4_CALENDAR_FREE,cost)[2]["ending_balance"]
            item["growth_vs_calendar_free_pct"] = 100*(item["ending_balance"]/control - 1)
            if args.batch == "CP65":
                counters = json_read(HERE/item["receipt"])["unified"]["Counters"]
                item["d1_context"] = {key:counters.get(key,0)
                    for key in ("D1756IncumbentAllowed","D1756IncumbentRejected")}
    if args.prefix:
        full = args.runs/"v9-v4-swing-original-router-B1"
        result["physical_prefix"] = prefix_report(full, args.prefix)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("batch", choices=("CP59","CP60","CP61","CP62","CP63","CP65","R12_HISTORY"))
    p.add_argument("--runs", type=Path)
    p.add_argument("--prefix", type=Path)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.batch != "R12_HISTORY" and args.runs is None:
        p.error("--runs is required for native audits")
    write_terminal(args)
