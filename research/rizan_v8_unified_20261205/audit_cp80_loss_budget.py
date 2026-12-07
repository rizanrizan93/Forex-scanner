"""Audit CP80 native sizing and admission experiments against the pinned CP56 control."""
import argparse
import json
from pathlib import Path

from audit_cp17b_recovery import HERE, read, row, verify_wallet
from audit_cp78_xau_funnel import CONTROL, growth
from run_replay import CANONICAL, digest
from validate_native import load


def first_different_fill(control, candidate):
    fields = ("EntryTime", "SymbolName", "Label", "Side", "VolumeInUnits")

    def ordered(native):
        return sorted(tuple(o[key] for key in fields) for o in native["OrderLedger"])

    for left, right in zip(ordered(control), ordered(candidate)):
        if left != right:
            return {"control": dict(zip(fields, left)), "candidate": dict(zip(fields, right))}
    return None


def main():
    parser = argparse.ArgumentParser()
    for name in ("runs", "controls", "receipts", "runtime", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--source15-policy", action="store_true",
                        help="Audit the original rank and veto experiment")
    parser.add_argument("--disabled-control", type=Path, required=True)
    args = parser.parse_args()
    modes = ("rank", "veto") if args.source15_policy else ("seed", "shared")
    switch = "RESEARCH_CP80_SEED_POLICY" if args.source15_policy else "RESEARCH_CP80_LOSS_BUDGET"
    arm_prefix = "v9-cp17b-seed" if args.source15_policy else "v9-early-loss-budget"
    prereg = ("V9_CP80_SOURCE15_CAPACITY_PREREG.json" if args.source15_policy
              else "V9_CP80_EARLY_LOSS_BUDGET_PREREG.json")
    runtime = digest(args.runtime)
    disabled_run = read(args.disabled_control / "run.json")
    if disabled_run["runtime_sha256"] != runtime or switch in disabled_run["control_variables"]:
        raise ValueError("Expected a disabled control from the same compiled runtime")
    results = []
    for cost in (1, 2):
        control, prior_sha = load(args.controls / f"B{cost}")
        prior = read(HERE / f"receipts/{CONTROL}_B{cost}.json")
        stock_run = read(args.controls / f"B{cost}" / "run.json")
        verify_wallet(control, prior_sha, prior)
        if cost == 1:
            _, disabled_sha = load(args.disabled_control)
            if disabled_sha != prior_sha:
                raise ValueError("Disabled CP80 affected the native financial control")
        for mode in modes:
            location = args.runs / f"{mode}-B{cost}"
            native, sha = load(location)
            run = read(location / "run.json")
            arm = f"{arm_prefix}-{mode}"
            rec = read(args.receipts / f"{arm}_B{cost}.json")
            verify_wallet(native, sha, rec)
            base_flags = {k: v for k, v in stock_run["control_variables"].items()
                          if k not in ("RESEARCH_CP78_XAU_TRACE", "RESEARCH_CONFIGS")}
            run_flags = {k: v for k, v in run["control_variables"].items() if k != "RESEARCH_CONFIGS"}
            if (run["runtime_sha256"] != runtime or run["runtime_inputs"] != CANONICAL or
                run["arm"] != arm or run["base_arm"] != CONTROL or run["cost"] != cost or
                rec["profile_sha256"] != prior["profile_sha256"] or
                digest(location / "profile.json") != prior["profile_sha256"] or
                run_flags != {**base_flags, switch: mode}):
                raise ValueError(f"Wrong CP80 provenance in {location}")
            out = row(native, rec)
            metrics = rec["unified"]["Counters"]
            reductions = dict(
                xau_seed=metrics.get("Cp80XauSeedReduced", 0),
                eur_seed=metrics.get("Cp80EurSeedReduced", 0),
                native_growth=rec["risk_gate"].get("cp80NativeBudgetReductions", 0),
            )
            if args.source15_policy:
                reductions = {k: v for k, v in metrics.items() if k.startswith("Cp80Seed")}
                if not any(k.startswith("Cp80SeedMatured:") for k in reductions):
                    raise ValueError(f"Settled evidence path was not exercised in {location}")
            elif not reductions["xau_seed"] or bool(reductions["native_growth"]) != (mode == "shared"):
                raise ValueError(f"Risk budget intervention did not reach its expected path in {location}")
            out.update(
                mode=mode, proposal_or_budget_reductions=reductions,
                growth=growth(native), control_growth=growth(control),
                terminal_delta_pct=100 * (out["ending_balance"] / prior["ending_balance"] - 1),
                first_native_fill_divergence=first_different_fill(control, native),
            )
            results.append(out)
    eligible = [mode for mode in modes if
                all(r["terminal_delta_pct"] > 0 and all(r["gates"].values())
                    for r in results if r["mode"] == mode)]
    args.output.write_text(json.dumps(dict(
        status="PAIRED_ELIGIBLE_FOR_FOLLOW_UP" if eligible else "PAIRED_NATIVE_TERMINAL_NO_PROMOTION",
        prereg=prereg, control=CONTROL, eligible=eligible,
        canonical_inputs=CANONICAL, disabled_control_raw_exact=True,
        disabled_control_runtime_sha256=disabled_run["runtime_sha256"],
        rows=results,
    ), indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
