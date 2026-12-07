"""Reconcile the CP84 same-side override and its restored fill P&L."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from audit_cp83_daily_quota import CONTROL, HERE, METRICS, gates, pnl_summary, read_orders


def audit(runs, receipts):
    archive = json.loads((HERE / CONTROL).read_text())
    controls = [row for row in archive["rows"] if row["mode"] == "veto"]
    rows = []
    for control in controls:
        cost = control["cost"]
        baseline = runs / f"control-B{cost}"
        baseline_orders = read_orders(baseline, control["raw_receipt_sha256"])
        manifest = json.loads((baseline / "run.json").read_text())
        baseline_gate = json.loads((baseline / "receipt.json.v5_gate.json").read_text())
        late_orders = defaultdict(list)
        for order in baseline_orders:
            if order["ClosingTime"] >= "2019-01-01":
                source = "SOURCE15" if order["Label"].startswith("RZSEED|") else "native"
                late_orders[f'{order["SymbolName"]}/{source}'].append(order["NetProfit"])

        receipt = receipts / f"v9-source15-directional-veto_B{cost}.json"
        result = json.loads(receipt.read_text())
        flags = result["control_variables"]
        if (result["cost"] != cost or result["canonical_inputs"] != archive["canonical_inputs"]
                or result["profile_sha256"] != control["profile_sha256"]
                or result["runtime_sha256"] != manifest["runtime_sha256"]
                or flags.get("RESEARCH_CP84_DIRECTIONAL_VETO") != "1"
                or flags.get("RESEARCH_CP80_SEED_POLICY") != "veto"):
            raise ValueError(f"Unexpected CP84 inputs or runtime in {receipt}")

        orders = read_orders(runs / f"directional-B{cost}", result["raw_receipt_sha256"])
        unified = result["unified"]
        labels = set(unified["Cp84DirectionalRestoredFills"])
        recovered = [order for order in orders if order["Label"] in labels]
        if len(recovered) != len(labels):
            raise ValueError(f"Unreconciled CP84 restored orders in {receipt}")

        rows.append({
            "cost": cost, "receipt": f"receipts/{receipt.name}",
            "control_balance": control["ending_balance"],
            "control_order_gate_rejections": baseline_gate["denied"],
            "control_orders_closed_since_2019": {key: pnl_summary(values)
                                                 for key, values in sorted(late_orders.items())},
            **{key: result[key] for key in METRICS},
            "gates": gates(result, control),
            "terminal_delta_pct": 100 * (result["ending_balance"] / control["ending_balance"] - 1),
            "raw_receipt_sha256": result["raw_receipt_sha256"],
            "runtime_sha256": result["runtime_sha256"],
            "end_balance_by_year": {row["Year"]: row["End"] for row in result["annual"]},
            "restored_proposals_by_symbol_side": {
                key.removeprefix("Cp84DirectionalVetoLifted:"): count
                for key, count in unified["Counters"].items()
                if key.startswith("Cp84DirectionalVetoLifted:")
            },
            "restored_actual_fills": {
                f"{symbol}/{side}": pnl_summary(row["NetProfit"] for row in recovered
                    if row["SymbolName"] == symbol and row["Side"] == side)
                for symbol in ("EURUSD", "XAUUSD") for side in ("Buy", "Sell")
            },
        })
    return {
        "status": "PAIRED_NATIVE_TERMINAL_NO_PROMOTION",
        "control": CONTROL, "prereg": "V9_CP84_SOURCE15_DIRECTIONAL_VETO_PREREG.json",
        "disabled_control_raw_exact": {row["cost"]: True for row in rows},
        "attribution_note": "Restored fills were linked by native owner label. Their direct P&L "
                            "excludes the effect of displaced or resized orders.",
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", required=True, type=Path)
    parser.add_argument("--receipts", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(audit(args.runs, args.receipts), indent=2, allow_nan=False) + "\n")
