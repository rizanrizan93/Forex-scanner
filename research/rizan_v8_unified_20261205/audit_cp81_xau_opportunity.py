"""Audit CP81 and CP82 restored orders and wallet growth against the exact CP80 veto."""
import argparse
import json
from math import fsum
from pathlib import Path

from audit_cp17b_recovery import HERE, read, row, verify_wallet
from audit_cp78_xau_funnel import LATE_START_TICKS, filled_baskets, growth
from run_replay import CANONICAL, digest
from validate_native import load

CONTROL = "v9-cp17b-seed-veto"
MODES = ("route", "route-minimum")


def restored_outcomes(fills, signals):
    windows = {"full": [], "through_2018": [], "after_2018": []}
    for (ticks, _), orders in fills.items():
        if ticks not in signals:
            continue
        pnl = fsum(o["NetProfit"] for o in orders)
        windows["full"].append(pnl)
        windows["after_2018" if ticks >= LATE_START_TICKS else "through_2018"].append(pnl)
    return {period: {"filled_baskets": len(values), "winning_baskets": sum(pnl > 0 for pnl in values),
                     "actual_net_pnl_usd": fsum(values)}
            for period, values in windows.items()}


def main():
    parser = argparse.ArgumentParser()
    for name in ("runs", "controls", "receipts", "runtime", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--vintage-context", type=Path)
    args = parser.parse_args()
    vintage = args.vintage_context is not None
    modes = ("vintage",) if vintage else MODES
    prereg = "V9_CP82_XAU_VINTAGE_REROUTE_PREREG.json" if vintage else "V9_CP81_XAU_OPPORTUNITY_PREREG.json"
    control_cost = 2 if vintage else 1
    runtime = digest(args.runtime)
    rows = []
    for cost in (1, 2):
        control_dir = args.controls / f"veto-B{cost}"
        control, control_hash = load(control_dir)
        control_record = read(HERE / f"receipts/{CONTROL}_B{cost}.json")
        control_run = read(control_dir / "run.json")
        verify_wallet(control, control_hash, control_record)
        comparison_fills = filled_baskets(control)
        if cost == control_cost:
            disabled_dir = args.runs / f"control-B{cost}"
            _, disabled_hash = load(disabled_dir)
            disabled_run = read(disabled_dir / "run.json")
            if disabled_hash != control_hash or disabled_run["runtime_sha256"] != runtime:
                raise ValueError("CP81 disabled-control native wallet does not match")
        for mode in modes:
            arm = f"v9-xau-opportunity-{mode}"
            folder = args.runs / f"{mode}-B{cost}"
            native, sha = load(folder)
            rec = read(args.receipts / f"{arm}_B{cost}.json")
            run = read(folder / "run.json")
            verify_wallet(native, sha, rec)
            base_flags = {key: value for key, value in control_run["control_variables"].items()
                          if key != "RESEARCH_CONFIGS"}
            flags = {key: value for key, value in run["control_variables"].items() if key != "RESEARCH_CONFIGS"}
            if vintage:
                base_flags.update(RESEARCH_CP82_VINTAGE_REROUTE="1",
                                  RESEARCH_XAU_VINTAGE_CONTEXT=flags.get("RESEARCH_XAU_VINTAGE_CONTEXT"))
                if run.get("xau_vintage_context_sha256") != digest(args.vintage_context):
                    raise ValueError(f"Wrong point-in-time input in {folder}")
            else:
                base_flags["RESEARCH_CP81_XAU_OPPORTUNITY"] = mode
            if (run["arm"] != arm or run["runtime_inputs"] != CANONICAL or run["cost"] != cost or
                run["runtime_sha256"] != runtime or rec["profile_sha256"] != control_record["profile_sha256"] or
                digest(folder / "profile.json") != control_record["profile_sha256"] or
                flags != base_flags):
                raise ValueError(f"Unexpected CP81 provenance for {folder}")
            extra = frozenset(rec["unified"]["Cp81RestoredXauSignals"] or [])
            risk_gate = rec["risk_gate"]
            if mode != "route-minimum" and (risk_gate["cp81MinimumSizingCalls"] or risk_gate["cp81MinimumAdmissions"]):
                raise ValueError("Minimum lot experiment activated in the route-only mode")
            result = row(native, rec)
            fills = filled_baskets(native)
            additional = {key: orders for key, orders in fills.items() if key not in comparison_fills}
            result.update(
                mode=mode, restored_xau_intents=len(extra), restored_xau_orders=restored_outcomes(fills, extra),
                additional_xau_fills_vs_previous_mode=restored_outcomes(additional, {key[0] for key in additional}),
                minimum_size_evaluations=risk_gate["cp81MinimumSizingCalls"],
                minimum_size_admissions=risk_gate["cp81MinimumAdmissions"],
                growth=growth(native), control_growth=growth(control),
                terminal_delta_pct=100 * (result["ending_balance"] / control_record["ending_balance"] - 1),
            )
            rows.append(result)
            comparison_fills = fills
    eligible = [mode for mode in modes if all(
        r["terminal_delta_pct"] > 0 and
        r["growth"]["growth_multiple_after_2018"] > r["control_growth"]["growth_multiple_after_2018"] and
        all(r["gates"].values()) for r in rows if r["mode"] == mode)]
    report = dict(
        status="PAIRED_ELIGIBLE_FOR_FOLLOW_UP" if eligible else "PAIRED_NATIVE_TERMINAL_NO_PROMOTION",
        prereg=prereg, control=CONTROL, eligible=eligible, canonical_inputs=CANONICAL,
        disabled_control_raw_exact=True, disabled_control_cost=control_cost, rows=rows,
    )
    if args.vintage_context:
        report["vintage_context_sha256"] = digest(args.vintage_context)
        report["vintage_manifest_sha256"] = digest(args.vintage_context.with_suffix(".manifest.json"))
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
