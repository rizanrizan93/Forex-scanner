#!/usr/bin/env python3
"""Verify a paired native suite against the protected 2023 and 2024 endpoints."""
import argparse
import json
from pathlib import Path

from qualify_medium import read_json, sha, source_contract


CLASSIFICATION = "ACTUAL_NATIVE_MEDIUM_COHORT_BIRTH_DIAGNOSTIC"


def load(directory, year):
    report = read_json(directory / "MEDIUM_HISTORICAL_PILOT.json")
    if report["classification"] != CLASSIFICATION or report["start"] != year or report["continuous"]:
        raise ValueError(f"Unexpected cohort diagnostic {directory}")
    if report["xau_admission"] != "archived" or report["external_shadow_performance_file"]:
        raise ValueError(f"Unexpected historical input mode in {directory}")
    if report["price_sha256"] != source_contract(year, False)["input_sha256"]:
        raise ValueError(f"Changed historical prices in {directory}")
    arms = {row["cost"]: row for row in report["cost_arms"]}
    if len(report["cost_arms"]) != 2 or arms.keys() != {1, 2}:
        raise ValueError(f"Missing paired-cost arms in {directory}")
    for cost, row in arms.items():
        if sha(directory / "receipts" / f"Medium-{cost}.json.gz") != row["receipt_sha256"]:
            raise ValueError(f"Receipt digest mismatch in {directory}")
    return report, arms


def compare(start, holdout):
    baseline, cohort = load(start, 2023)
    control, reference = load(holdout, 2024)
    fields = ("runtime_sha256", "cohort_birth_policy", "xau_admission", "input_cutoff", "price_sha256")
    for field in fields:
        if baseline[field] != control[field]:
            raise ValueError(f"The 2024 holdout differs on {field}")

    rows = []
    for cost in (1, 2):
        recovered, held = cohort[cost], reference[cost]
        metrics = ("candidate", "medium_frozen", "floating_dd", "max_margin",
                   "switches", "baskets", "receipt_sha256")
        rows.append({
            "cost": cost,
            "start_2023": {key: recovered[key] for key in metrics},
            "start_2024": {key: held[key] for key in metrics},
            "restores_2023": recovered["candidate"] >= recovered["medium_frozen"],
            "protects_2024": held["candidate"] >= held["medium_frozen"],
            "no_inversion": recovered["candidate"] >= held["candidate"],
            "historical_limits": all(a["floating_dd"] < 60 and a["max_margin"] <= 50 for a in (recovered, held)),
            "complete_ledgers": all(a["errors"] == a["open_positions"] == a["forced_closes"] == 0
                                    for a in (recovered, held)),
        })
    gates = ("restores_2023", "protects_2024", "no_inversion", "historical_limits", "complete_ledgers")
    return {
        "classification": "PAIRED_NATIVE_2023_HISTORICAL_RECOVERY",
        "verdict": "PASS" if all(row[gate] for row in rows for gate in gates) else "FAIL",
        **{name: baseline[name] for name in fields},
        "scope": "Historical synthetic M1 with two starts, two cost scenarios and archived XAU admission.",
        "deployable": False,
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start_2023", type=Path)
    parser.add_argument("holdout_2024", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(compare(args.start_2023, args.holdout_2024), indent=2) + "\n")
