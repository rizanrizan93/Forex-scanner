"""Compare SOURCE15 daily quota arms with exact CP80 veto control replays."""

import argparse
import gzip
import json
import math
from collections import defaultdict
from pathlib import Path

from run_replay import digest

HERE = Path(__file__).resolve().parent
CONTROL = "V9_CP80_SOURCE15_CAPACITY_TERMINAL.json"
PREREG = "V9_CP83_SOURCE15_DAILY_QUOTA_PREREG.json"
METRICS = (
    "ending_balance", "floating_dd_pct", "margin_max_pct", "baskets",
    "avg_baskets_per_calendar_month", "sampled_equity_worst_p95",
    "daily_regime_worst_p95", "cash_reconciliation_residual_usd",
)


def read_orders(directory, expected_hash):
    raw, = directory.glob("*.json.gz")
    if (directory / "exit_code").read_text().strip() != "0" or digest(raw) != expected_hash:
        raise ValueError(f"Missing exact terminal receipt in {directory}")
    with gzip.open(raw, "rt") as stream:
        return json.load(stream)["OrderLedger"]


def source15_orders(orders):
    groups = defaultdict(list)
    for row in orders:
        fields = row["Label"].split("|")
        if fields[0] != "RZSEED":
            continue
        family = fields[2].split(":")[0]
        key = (row["SymbolName"], fields[1], family, row["Side"])
        groups[key].append(row["NetProfit"])
    return {(key, index): value for key, values in groups.items()
            for index, value in enumerate(values)}


def pnl_summary(values):
    values = list(values)
    return {
        "orders": len(values),
        "winning": sum(value > 0 for value in values),
        "losing": sum(value < 0 for value in values),
        "net_pnl": math.fsum(values),
    }


def gates(result, control):
    return {
        "growth_improved": result["ending_balance"] > control["ending_balance"],
        "floating_dd": result["floating_dd_pct"] < 60,
        "margin": result["margin_max_pct"] <= 50,
        "sampled_equity_mc": result["sampled_equity_worst_p95"] < 60,
        "daily_regime_mc": result["daily_regime_worst_p95"] < 60,
        "basket_frequency": result["avg_baskets_per_calendar_month"] >= 15,
    }


def compare_fills(before, after):
    base, candidate = source15_orders(before), source15_orders(after)
    added = candidate.keys() - base.keys()
    displaced = base.keys() - candidate.keys()
    retained = base.keys() & candidate.keys()
    return {
        asset: {
            "added": pnl_summary(candidate[key] for key in sorted(added) if key[0][0] == asset),
            "displaced": pnl_summary(base[key] for key in sorted(displaced) if key[0][0] == asset),
            "matched_pnl_delta": math.fsum(candidate[key] - base[key] for key in sorted(retained)
                                          if key[0][0] == asset),
        }
        for asset in ("EURUSD", "XAUUSD")
    }


def audit(runs, receipts):
    archive = json.loads((HERE / CONTROL).read_text())
    controls = {row["cost"]: row for row in archive["rows"] if row["mode"] == "veto"}
    rows = []
    for cost, control in sorted(controls.items()):
        control_run = runs / f"control-B{cost}"
        before = read_orders(control_run, control["raw_receipt_sha256"])
        manifest = json.loads((control_run / "run.json").read_text())
        control_receipt = json.loads((HERE / control["receipt"]).read_text())
        control_counters = control_receipt["unified"]["Counters"]
        for mode in ("fills", "off"):
            receipt = receipts / f"v9-source15-quota-{mode}_B{cost}.json"
            result = json.loads(receipt.read_text())
            if (result["cost"] != cost or result["canonical_inputs"] != archive["canonical_inputs"]
                    or result["profile_sha256"] != control["profile_sha256"]
                    or result["runtime_sha256"] != manifest["runtime_sha256"]
                    or result["control_variables"]["RESEARCH_CP83_DAILY_QUOTA"] != mode
                    or result["control_variables"]["RESEARCH_CP80_SEED_POLICY"] != "veto"):
                raise ValueError(f"Unexpected control policy or input pins in {receipt}")
            after = read_orders(runs / f"{mode}-B{cost}", result["raw_receipt_sha256"])
            counters = result["unified"]["Counters"]
            rows.append({
                "mode": mode, "cost": cost, "receipt": f"receipts/{receipt.name}",
                "control_balance": control["ending_balance"],
                "control_daily_quota_rejections": control_counters.get("DailyContractLimit", 0),
                **{key: result[key] for key in METRICS},
                "gates": gates(result, control),
                "terminal_delta_pct": 100 * (result["ending_balance"] / control["ending_balance"] - 1),
                "raw_receipt_sha256": result["raw_receipt_sha256"],
                "runtime_sha256": result["runtime_sha256"],
                "end_balance_by_year": {row["Year"]: row["End"] for row in result["annual"]},
                "daily_quota_rejections": counters.get("DailyContractLimit", 0),
                "native_rejections": counters.get("NativeAdmissionRejected", 0),
                "beyond_prior_filled_quota": {
                    asset: counters.get(f"Cp83FillBeyondDailyQuota:{symbol}", 0)
                    for symbol, asset in enumerate(("EURUSD", "XAUUSD"))
                },
                "source15_fill_path_comparison": compare_fills(before, after),
            })
    return {
        "status": "PAIRED_NATIVE_TERMINAL_NO_PROMOTION",
        "control": CONTROL, "prereg": PREREG,
        "disabled_control_raw_exact": {cost: True for cost in sorted(controls)},
        "attribution_note": "Differences compare two continuous wallets. Even matched fills can "
                            "have different size or execution after their equity paths diverge.",
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", required=True, type=Path)
    parser.add_argument("--receipts", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(audit(args.runs, args.receipts), indent=2, allow_nan=False) + "\n")
