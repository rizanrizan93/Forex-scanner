"""Verify the CP77 replay pair and attribute actual native growth order sizes."""
import argparse
from collections import defaultdict
from datetime import date
import json
from math import fsum
from pathlib import Path
from statistics import median

from audit_cp17b_recovery import CONTROL, HERE, read, row, verify_wallet
from run_replay import CANONICAL, digest
from validate_native import load

ARM = "v9-cp17b-xau-paired-loss"
LATE_START_TICKS = (date(2019, 1, 1) - date(1, 1, 1)).days * 864_000_000_000


def late_order_sizes(native):
    volumes = defaultdict(list)
    for order in native["OrderLedger"]:
        if order["ClosingTime"][:4] >= "2019" and not order["Label"].startswith("RZSEED|"):
            volumes[order["SymbolName"]].append(order["VolumeInUnits"])
    return {symbol: {"filled_orders": len(units), "total_volume_units": fsum(units),
                     "median_units_per_order": median(units), "max_units_per_order": max(units)}
            for symbol, units in sorted(volumes.items())}


def report(runs, legacy, controls, receipts, runtime):
    def xau_signals(native):
        signals = set()
        for order in native["OrderLedger"]:
            if order["SymbolName"] == "XAUUSD" and order["Label"].startswith("RZXRC1|"):
                ticks = int(order["Label"].split("|")[1])
                if ticks >= LATE_START_TICKS:
                    signals.add((ticks, order["Side"]))
        return signals

    rows = []
    archived = read(HERE / "V9_CP76_CP17B_NATIVE_BUDGET_TERMINAL.json")["historical_legacy"]
    for cost in (1, 2):
        folder = runs / f"B{cost}"
        native, sha = load(folder)
        run = read(folder / "run.json")
        record = read(receipts / f"{ARM}_B{cost}.json")
        verify_wallet(native, sha, record)
        control_record = read(HERE / f"receipts/{CONTROL}_B{cost}.json")
        prior, prior_sha = load(controls / f"{CONTROL}-B{cost}")
        verify_wallet(prior, prior_sha, control_record)
        old, old_sha = load(legacy / f"B{cost}")
        if (run["arm"] != ARM or run["base_arm"] != CONTROL or run["cost"] != cost or
            run["runtime_inputs"] != CANONICAL or record["profile_sha256"] != control_record["profile_sha256"] or
            record["runtime_sha256"] != digest(runtime) or
            old_sha != archived[cost - 1]["raw_receipt_sha256"]):
            raise ValueError(f"Invalid CP77 replay provenance for cost={cost}")
        counters = record["unified"]["Counters"]
        entry = row(native, record)
        historical_signals, prior_signals, candidate_signals = map(xau_signals, (old, prior, native))
        entry.update(
            veto_checks=counters.get("Cp17bXauPairedLossClear", 0) + counters.get("Cp17bXauPairedLossBlocked", 0),
            vetoes=counters.get("Cp17bXauPairedLossBlocked", 0),
            vs_donor_control_pct=100 * (entry["ending_balance"] / control_record["ending_balance"] - 1),
            late_native_filled_exposure={
                "historical_cp17b": late_order_sizes(old), "unified_donor_control": late_order_sizes(prior),
                "unified_cp77": late_order_sizes(native)},
            late_native_xau_matched_filled_signal={
                "historical_cp17b": len(historical_signals), "unified_donor_control": len(prior_signals),
                "unified_cp77": len(candidate_signals),
                "historical_and_control": len(historical_signals & prior_signals),
                "historical_and_cp77": len(historical_signals & candidate_signals),
            },
        )
        rows.append(entry)
    eligible = all(r["vs_donor_control_pct"] > 0 and all(r["gates"].values()) for r in rows)
    return json.dumps({
        "status": "PAIRED_ELIGIBLE_FOR_FOLLOW_UP" if eligible else "PAIRED_NATIVE_TERMINAL_NO_PROMOTION",
        "prereg": "V9_CP77_CP17B_PAIRED_LOSS_PREREG.json",
        "exposure_scope": "Native broker volume units grouped by symbol, covering orders closed from 2019 to cutoff. Virtual child multiplicity is not counted as executed order count.",
        "matched_signal_scope": "Unique filled native XAU baskets keyed by original signal ticks from the owned order label and side, from 2019 to cutoff. Descriptive fill overlap does not isolate admission from available risk budget.",
        "rows": rows,
    }, indent=2, allow_nan=False) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("runs", "legacy", "controls", "receipts", "runtime", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(report(args.runs, args.legacy, args.controls, args.receipts, args.runtime))
