"""Join native CP73 child execution to the verified complete wallet receipts."""

import argparse
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
from statistics import mean, median

from run_replay import CANONICAL, SIGNALS, digest
from validate_native import load, prefix_equal


BASE = "v9-xau-displacement-full"
CUTOFF = "2026-11-13T03:00:00Z"


def read(path):
    return json.loads(path.read_text())


def xau_activity(native):
    windows = {"full":[],"2012_to_2018":[],"2019_to_2026":[]}
    for order in native["OrderLedger"]:
        if order["SymbolName"]=="XAUUSD" and order["Label"].startswith("RZXRC1|"):
            windows["full"].append(order)
            windows["2012_to_2018" if order["EntryTime"][:4]<"2019" else "2019_to_2026"].append(order)
    report = {}
    for label, orders in windows.items():
        grouped = defaultdict(list)
        for order in orders:
            grouped[order["Label"].split("|")[1]].append(order)
        quantities = [o["VolumeInUnits"] for o in orders]
        first = [min(bucket,key=lambda trade:trade["EntryTime"])["VolumeInUnits"] for bucket in grouped.values()]
        pnls = [math.fsum(o["NetProfit"] for o in bucket) for bucket in grouped.values()]
        report[label] = {"native_orders":len(orders),"native_baskets":len(grouped),
                         "positive_baskets":sum(pnl>0 for pnl in pnls),"net_pnl_usd":math.fsum(pnls),
                         "total_child_units":math.fsum(quantities),"max_child_per_filled_order":max(quantities,default=0),
                         "avg_child_per_filled_order":mean(quantities) if quantities else 0,
                         "median_child_per_filled_order":median(quantities) if quantities else 0,
                         "mean_child_per_first_filled_order":mean(first) if first else 0}
    return report


def limit_metrics(row):
    return dict(floating_dd=row["floating_dd_pct"]<60,margin=row["margin_max_pct"]<=50,
                sampled_mc=row["sampled_equity_worst_p95"]<60,regime_mc=row["daily_regime_worst_p95"]<60,
                frequency=row["avg_baskets_per_calendar_month"]>=15)


def main():
    parser = argparse.ArgumentParser()
    for name in ("runs","control-runs","receipts","runtime","output"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    parser.add_argument("--experiment",choices=("cp73","cp75"),default="cp73")
    parser.add_argument("--physical-prefix",type=Path)
    args = parser.parse_args()
    protected = args.experiment=="cp75"
    modes = ("protect","scale") if protected else ("capacity","paired")
    stem = "v9-xau-protected" if protected else "v9-xau-children"
    audit_prefix = "XauProtectedAdd" if protected else "XauExpandedChildren"
    prereg = "V9_CP75_XAU_PROTECTED_ADDON_PREREG.json" if protected else "V9_CP73_XAU_CHILD_CAPACITY_PREREG.json"
    controls = {}
    for c in (1,2):
        dir_name = args.control_runs/f"{BASE}-B{c}"
        control,sha = load(dir_name)
        prior = read(args.receipts/f"{BASE}_B{c}.json")
        if sha!=prior["raw_receipt_sha256"] or control["Summary"]["ActualCutoff"]!=CUTOFF:
            raise ValueError("CP63 frozen control receipt mismatch")
        controls[c] = (control, prior)
    disabled,disabled_sha = load(args.runs/"control-B1")
    if disabled != controls[1][0] or disabled_sha!=controls[1][1]["raw_receipt_sha256"]:
        raise ValueError("Optional research code changed disabled-control execution")
    rows = []
    protected_orders = {}
    runtime = digest(args.runtime)
    for mode in modes:
        for cost in (1,2):
            arm = f"{stem}-{mode}"
            folder = args.runs/f"{mode}-B{cost}"
            candidate,sha = load(folder)
            run = read(folder/"run.json")
            receipt = f"{arm}_B{cost}.json"
            record = read(args.receipts/receipt)
            annual = candidate["Annual"]
            if (run["arm"]!=arm or run["base_arm"]!=BASE or run["cost"]!=cost or run["variant"]!="canonical" or
                run["runtime_sha256"]!=runtime or record["runtime_sha256"]!=runtime or
                run["runtime_inputs"]!=CANONICAL or run["source15"]!=SIGNALS or sha!=record["raw_receipt_sha256"] or
                digest(folder/"profile.json")!=record["profile_sha256"] or
                candidate["Summary"]["ActualCutoff"]!=CUTOFF or candidate["CashFlows"] or len(annual)!=15 or
                annual[0]["Start"]!=100 or any(y["Deposits"]!=0 for y in annual) or
                abs(record["cash_reconciliation_residual_usd"])>1e-6):
                raise ValueError(f"Native provenance or wallet mismatch in {folder}")
            control, prior = controls[cost]
            keys = ("ending_balance","floating_dd_pct","sampled_equity_worst_p95","daily_regime_worst_p95",
                    "margin_max_pct","baskets","avg_baskets_per_calendar_month","pf","raw_receipt_sha256",
                    "runtime_sha256","profile_sha256","cash_reconciliation_residual_usd","target_gap_usd")
            row = {k:record[k] for k in keys}
            early = next(y["End"] for y in annual if y["Year"]==2018)
            control_early = next(y["End"] for y in control["Annual"] if y["Year"]==2018)
            row.update(arm=arm,cost=cost,wider_spread=False,receipt="receipts/"+receipt,
                       end_2018=early,versus_cp63_end_pct=100*(row["ending_balance"]/prior["ending_balance"]-1),
                       versus_cp63_end_2018_pct=100*(early/control_early-1),gates=limit_metrics(row),
                       xau_modeled_activity=xau_activity(candidate),cp63_xau_modeled_activity=xau_activity(control),
                       counters={k:v for k,v in record["unified"]["Counters"].items() if k.startswith(audit_prefix)})
            if protected and not row["counters"].get("XauProtectedAddClosedBarChecks"):
                raise ValueError(f"Protected-add switch never reached the native closed-bar loop in {folder}")
            if protected and mode=="scale":
                protect = next(r for r in rows if r["arm"]==f"{stem}-protect" and r["cost"]==cost)
                row["versus_protect_end_pct"] = 100*(row["ending_balance"]/protect["ending_balance"]-1)
                def key(order):
                    return order["EntryTime"],order["SymbolName"],order["Label"]
                old = {key(order) for order in protected_orders[cost]}
                first = min((z for z in candidate["OrderLedger"] if key(z) not in old),key=key,default=None)
                if first:
                    row["first_order_absent_from_protect_control"] = {k:first[k] for k in
                        ("EntryTime","ClosingTime","SymbolName","VolumeInUnits","NetProfit")}
            elif protected:
                protected_orders[cost] = candidate["OrderLedger"]
            rows.append(row)
    eligible = []
    for mode in modes:
        pair = [r for r in rows if r["arm"]==f"{stem}-{mode}"]
        if all((protected or r["versus_cp63_end_2018_pct"]>0) and
               r["versus_cp63_end_pct"]>0 and all(r["gates"].values()) for r in pair):
            eligible.append(mode)
    d = dict(status="PAIRED_ELIGIBLE_FOR_WIDER_STRESS" if eligible else "PAIRED_NATIVE_TERMINAL_NO_PROMOTION",
             prereg=prereg,control=BASE,cutoff=CUTOFF,
             runtime_sha256=runtime,disabled_control_raw_exact=True,disabled_control_raw_sha256=disabled_sha,
             wider_stress_eligible=eligible,rows=rows)
    if args.physical_prefix:
        physical, prefix_sha = load(args.physical_prefix)
        reference, full_sha = load(args.runs/"scale-B1")
        run = read(args.physical_prefix/"run.json")
        if (not protected or run["variant"]!="prefix" or run["arm"]!="v9-xau-protected-scale" or
            run["runtime_sha256"]!=runtime or not run.get("regenerated_source15") or
            any(run["runtime_inputs"][k]==CANONICAL[k] for k in CANONICAL)):
            raise ValueError("Expected independently physically truncated and regenerated CP75 inputs")
        cutoff = datetime.fromisoformat("2020-12-30T00:00:00+00:00")
        d["physical_prefix"] = dict(cost=1,scope="Physically truncated market feeds and regenerated modeled SOURCE15 and native source tapes",
                                    financial_cutoff_utc=cutoff.isoformat(),rows_equal=prefix_equal(reference,physical,cutoff),
                                    prefix_sha256=prefix_sha,full_sha256=full_sha,source15=run["regenerated_source15"],
                                    physical_input_sha256=run["runtime_inputs"])
    args.output.write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"status":d["status"],"rows":[{k:r[k] for k in ("arm","cost","end_2018","ending_balance",
                  "versus_cp63_end_pct","gates","counters")} for r in rows]}))


if __name__ == "__main__":
    main()
