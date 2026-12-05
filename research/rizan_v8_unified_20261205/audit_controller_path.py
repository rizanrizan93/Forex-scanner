"""Collect terminal native executions from the seeded market path pilot."""
from argparse import ArgumentParser
import json
import math
from pathlib import Path

from validate_native import load


def audit(run):
    data, sha = load(run)
    config = json.loads((run / "run.json").read_text())
    seed = int(config["control_variables"]["RESEARCH_V8_INTRAMINUTE_SEED"])
    risk = json.loads((run / "receipt.json.v5_gate.json").read_text())
    owners = json.loads((run / "receipt.json.unified.json").read_text())
    summary = data["Summary"]
    end = summary["EndingBalance"]
    residual = 100 + math.fsum(item["NetProfit"] for item in data["OrderLedger"]) - end
    if (abs(residual) > max(1e-6, abs(end) * 1e-10) or data["CashFlows"]
            or summary["OpenPositions"] or risk["Unresolved"] or owners["UnresolvedOwners"]):
        raise ValueError(f"Unreconciled wallet in {run}")

    return {
        "arm": config["arm"],
        "seed": seed,
        "cost": config["cost"],
        "ending_balance": end,
        "floating_dd_pct": summary["MaxEquityDDPct"],
        "margin_max_pct": summary["MaxObservedMarginPct"],
        "profit_factor": summary["PF"],
        "baskets": summary["Baskets"],
        "actual_cutoff": summary["ActualCutoff"],
        "cash_reconciliation_residual_usd": residual,
        "runtime_sha256": config["runtime_sha256"],
        "profile_sha256": config["profile_sha256"],
        "raw_receipt_sha256": sha,
        "canonical_inputs": config["runtime_inputs"],
        "source15_signal_hashes": config["source15"],
    }


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    rows = [audit(run) for run in args.runs]
    observed = {(row["seed"], row["cost"]) for row in rows}
    if observed != {(s, c) for s in (2026120601, 2026120602) for c in (1, 2)} or len(rows) != 4:
        raise ValueError("Expected the four preregistered paired executions")
    result = {
        "status": "NATIVE_PILOT_TERMINAL",
        "prereg": "CP37_CONTROLLER_PATH_PILOT_PREREG.json",
        "scope": "Seeded OHLC-conditional intraminute-order sensitivity. The controller re-executes each path.",
        "p95": None,
        "qualification": "Two paths per cost. No market-path tail validation or broker certification.",
        "rows": rows,
    }
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
