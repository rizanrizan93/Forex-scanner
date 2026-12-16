#!/usr/bin/env python3
"""Summarize accepted native receipts against the unchanged F3 benchmark."""
import argparse
import csv
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path

from build_f4_cohort_book import sha


def load(path):
    return json.loads(path.read_text())


def accepted(root, year, continuous=False):
    priority = root / "priority" / ("continuous" if continuous else str(year)) / "control"
    pilot = root / "ablation" / str(year)
    attempts = priority if continuous or not pilot.is_dir() else pilot
    records = {}
    for path in sorted(attempts.glob("*/*/accepted.json")):
        result = load(path)
        identity = result["identity"]
        mode, cost = identity["variant"], identity["cost"]
        receipts = list(path.parent.glob("*.json.gz"))
        if len(receipts) != 1 or sha(receipts[0]) != result["receipt_sha256"]:
            raise ValueError(f"Missing or changed accepted receipt {path}")
        if identity["start"] != year:
            raise ValueError(f"Wrong run window {path}")
        stats = {k: result[k] for k in ("balance", "dd", "margin", "baskets", "receipt_sha256",
                                         "ledger_residual", "order_ledger_residual")}
        stats["input_ancestry"] = {k: identity[k] for k in ("plan_sha256", "manifest_sha256", "book_sha256",
                                                            "cohort_sha256", "runtime_dll_sha256")}
        with gzip.open(receipts[0], "rt") as stream:
            cutoff = datetime.fromisoformat(json.load(stream)["Summary"]["ActualCutoff"])
        duration = cutoff - datetime(year, 1, 1, tzinfo=timezone.utc)
        if duration.total_seconds() <= 0:
            raise ValueError(f"Invalid actual cutoff {path}")
        stats.update(cutoff_utc=cutoff.isoformat(),
                     baskets_per_month=result["baskets"] * (86400 * 365.25 / 12) / duration.total_seconds())
        selector = result["selector"]
        stats.update(switches=len(selector["Switches"]), cohort_switches=selector.get("CohortSwitches", 0),
                     cross_wallet_switches=selector.get("CrossWalletSwitches", 0))
        records.setdefault(mode, {})[str(cost)] = stats
    return records


def main(args):
    baseline = load(args.baseline)
    output = {"checkpoint": "CP220F4_NATIVE_QUALIFICATION_20261216",
              "scope": "historical research, actual USD 100 shared wallet, leverage 1:200",
              "native_donor_arms_reused": 36,
              "rolling": [], "physical_prefix": [],
              "continuous_f3": {str(r["cost"]): r["EndingBalance"] for r in baseline["continuous"]["adaptive"]},
              "continuous_candidate": None,
              "mc": "deferred during financial qualification"}
    for row in baseline["rows"]:
        year = row["start"]
        summary = {"start": year, "end": row["end"], "full_five_years": row["full5"] == "True",
                   "f3": {"1": row["normal"], "2": row["stress"]}, "native": accepted(args.evidence, year)}
        if year == 2023:
            summary["prior_verified_receipts"] = "See HISTORICAL_ABLATION_PROGRESS.json for 11 prior arms."
        for variant, pair in summary["native"].items():
            for cost, run in pair.items():
                run["multiple_of_f3"] = run["balance"] / summary["f3"][cost]
            if set(pair) == {"1","2"}:
                summary.setdefault("paired_checks", {})[variant] = {
                    "positive_both": all(r["balance"] > 100 for r in pair.values()),
                    "exceeds_f3_both": all(r["multiple_of_f3"] > 1 for r in pair.values()),
                    "risk_gate_both": all(r["dd"] < 60 and r["margin"] <= 50 for r in pair.values()),
                    "million_both": all(r["balance"] >= 1_000_000 for r in pair.values()),
                }
        output["rolling"].append(summary)
    output["continuous_candidate"] = accepted(args.evidence, 2012, continuous=True) or None
    continuous = args.evidence / "priority" / "continuous" / "native"
    output["continuous_native_references"] = []
    for path in sorted(continuous.glob("*/*/*/accepted.json")):
        row = load(path)
        receipts = list(path.parent.glob("*.json.gz"))
        if len(receipts) != 1 or sha(receipts[0]) != row["receipt_sha256"]:
            raise ValueError(f"Missing or changed continuous receipt {path}")
        output["continuous_native_references"].append({
            "donor": row["mode"], "cost_multiple": row["cost"],
            "ending_balance_usd": row["summary"]["EndingBalance"],
            "floating_dd_pct": row["summary"]["MaxEquityDDPct"],
            "margin_pct": row["summary"]["MaxObservedMarginPct"],
            "receipt_sha256": row["receipt_sha256"], "plan_sha256": row["plan_sha256"],
        })
    for p in sorted(args.evidence.glob("PREFIX_*.json")):
        output["physical_prefix"].append(load(p))
    tmp = args.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(output, indent=2) + "\n")
    tmp.replace(args.out)
    if args.csv:
        with args.csv.open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["start", "end", "full_five_years", "variant", "cost_multiple", "balance_usd",
                             "f3_balance_usd", "floating_dd_pct", "margin_pct", "baskets", "baskets_per_month"])
            for row in output["rolling"]:
                for cost, control in row["f3"].items():
                    writer.writerow([row["start"], row["end"], row["full_five_years"], "F3_ARCHIVED", cost,
                                     control, control, "", "", "", ""])
                for variant, pair in row["native"].items():
                    for cost, run in pair.items():
                        writer.writerow([row["start"], row["end"], row["full_five_years"], variant, cost, run["balance"],
                                         row["f3"][cost], run["dd"], run["margin"], run["baskets"], run["baskets_per_month"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("evidence", "baseline", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--csv", type=Path)
    main(parser.parse_args())
