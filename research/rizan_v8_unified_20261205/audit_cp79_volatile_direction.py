"""Verify the CP79 paired native replay and annual compounding metrics."""
import argparse
import json
from pathlib import Path

from audit_cp17b_recovery import HERE, read, row, verify_wallet
from audit_cp78_xau_funnel import CONTROL, growth
from run_replay import CANONICAL, digest
from validate_native import load

ARM = "v9-xau-volatile-direction"


def main():
    parser = argparse.ArgumentParser()
    for name in ("runs", "controls", "receipts", "runtime", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    runtime = digest(args.runtime)
    rows = []
    for cost in (1, 2):
        folder = args.runs / f"B{cost}"
        native, sha = load(folder)
        run = read(folder / "run.json")
        record = read(args.receipts / f"{ARM}_B{cost}.json")
        verify_wallet(native, sha, record)
        prior, prior_sha = load(args.controls / f"B{cost}")
        prior_record = read(HERE / f"receipts/{CONTROL}_B{cost}.json")
        verify_wallet(prior, prior_sha, prior_record)
        if (run["arm"] != ARM or run["base_arm"] != CONTROL or run["cost"] != cost or
            run["runtime_inputs"] != CANONICAL or record["runtime_sha256"] != runtime or
            record["profile_sha256"] != prior_record["profile_sha256"]):
            raise ValueError(f"Wrong CP79 provenance for cost {cost}")
        counters = record["unified"]["Counters"]
        candidate = row(native, record)
        candidate.update(
            candidate_growth=growth(native), control_growth=growth(prior),
            vs_control_end_pct=100 * (candidate["ending_balance"] / prior_record["ending_balance"] - 1),
            volatile_direction_allowed=counters.get("Cp79VolatileTrendAllowed", 0),
            volatile_direction_rejected=counters.get("Cp79VolatileTrendRejected", 0),
        )
        if candidate["volatile_direction_allowed"] + candidate["volatile_direction_rejected"] == 0:
            raise ValueError("The volatile-trend decision was not exercised")
        rows.append(candidate)

    eligible = all(r["vs_control_end_pct"] > 0 and all(r["gates"].values()) for r in rows)
    report = {
        "status": "PAIRED_ELIGIBLE_FOR_FOLLOW_UP" if eligible else "PAIRED_NATIVE_TERMINAL_NO_PROMOTION",
        "prereg": "V9_CP79_XAU_VOLATILE_DIRECTION_PREREG.json",
        "control": CONTROL,
        "cutoff": "2026-11-13T03:00:00Z",
        "rows": rows,
    }
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
