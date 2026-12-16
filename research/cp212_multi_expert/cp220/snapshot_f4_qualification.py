#!/usr/bin/env python3
"""Summarize accepted native receipts against the unchanged F3 benchmark."""
import argparse
import json
from pathlib import Path

from build_f4_cohort_book import sha


def load(path):
    return json.loads(path.read_text())


def accepted(root, year):
    attempts = root / "ablation" / str(year)
    if not attempts.is_dir():
        attempts = root / "priority" / str(year) / "control"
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
    for p in sorted(args.evidence.glob("PREFIX_*.json")):
        output["physical_prefix"].append(load(p))
    tmp = args.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(output, indent=2) + "\n")
    tmp.replace(args.out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("evidence", "baseline", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    main(parser.parse_args())
