#!/usr/bin/env python3
"""Verify a paired native suite against the protected 2023 and 2024 endpoints."""
import argparse
import hashlib
import json
from pathlib import Path

from qualify_medium import ARCHIVE, PRICE_NAMES, read_json, read_receipt, sha, source_contract



CLASSIFICATION = "ACTUAL_NATIVE_MEDIUM_COHORT_BIRTH_DIAGNOSTIC"


def protected_rows():
    results = read_json(ARCHIVE / "F3_EPISODE_RESULTS_20261217.json")
    return {(row["identity"]["year"], row["identity"]["cost"]): row for row in results["rows"]
            if row["identity"]["variant"] == "medium" and row["identity"]["year"] in (2023, 2024)}


def financial_parity(directory, candidate, frozen):
    if candidate["medium_frozen"] != frozen["balance"]:
        raise ValueError("The reported protected benchmark differs from the original receipt")
    receipt = read_receipt(directory / "receipts" / f"Medium-{candidate['cost']}.json.gz")
    def digest(key):
        # Preserve the canonical JSON format used by the frozen episode audit.
        canonical = json.dumps(receipt[key], sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        return hashlib.sha256(canonical).hexdigest()
    exact = {key: digest(key) == expected for key, expected in frozen["finance_trace_sha256"].items()}
    fields = ("At", "From", "To", "Wallet")
    def trace(flips):
        return [tuple(flip[key] for key in fields) for flip in flips]
    exact["SwitchTimeModeAndWallet"] = trace(candidate["switch_trace"]) == trace(frozen["switch_log"])
    return exact


def load(directory, year):
    report = read_json(directory / "MEDIUM_HISTORICAL_PILOT.json")
    if report["classification"] != CLASSIFICATION or report["start"] != year or report["continuous"]:
        raise ValueError(f"Unexpected cohort diagnostic {directory}")
    if report["xau_admission"] != "archived" or report["external_shadow_performance_file"]:
        raise ValueError(f"Unexpected historical input mode in {directory}")
    locks = source_contract(year, False)["input_sha256"]
    if report["price_sha256"] != {name: locks[name] for name in PRICE_NAMES}:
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

    frozen = protected_rows()
    if set(frozen) != {(2023, 1), (2023, 2), (2024, 1), (2024, 2)}:
        raise ValueError("Missing protected paired-cost receipts")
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
            "protected_financial_parity_2023": financial_parity(start, recovered, frozen[2023, cost]),
            "protected_financial_parity_2024": financial_parity(holdout, held, frozen[2024, cost]),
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
