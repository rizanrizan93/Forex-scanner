#!/usr/bin/env python3
"""Run the episode-persistence toggle on the locked AB_GLOBAL contract."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import os
import subprocess

from build_f4_cohort_book import require, sha, timestamp
from native_replay_process import locked_input_path, run_native
from run_f4_2023_ablation import ENV_KEYS, PARITY_FIELDS, atomic, read_receipt, validate_runtime

F4C_DLL = "8a024a742fc1e614168f90c56b218eebb26510d20607337702de71e2f780e666"
GLOBAL_BOOK = "60dafa013425b04f7a5edbb8c55e3b04a2b6c36b9404b252f0641d175c051619"
REBUILT_BOOK_LOCKS = {2019: "b00e8437bb5468ac1056d83807bd4129ace36147ea273cdb76a855e25c4d9d23"}
PILOT_ORIGINAL = {
    2023: "33be9c3269744468e12d6e73ae285f5b5a740246c97144c368e2ae14732e0787",
    2024: "8601c195f20195bee0f31e8aa9ed8088eb1e971014046d89de118e89f25ef1c2",
}


def subset_digest(data):
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def contract(year, inputs, evidence):
    if year in PILOT_ORIGINAL:
        folder = inputs / "pilot"
        name = "f3_original_2023.csv" if year == 2023 else "f3_controlled_common_2024.csv"
        return folder / "f4c_pilot_plan.json", folder / name
    return inputs / str(year) / "plan.json", evidence / str(year) / "original.csv"


def run_trial(args, arm, global_results):
    variant, raw_year, raw_cost = arm.split(":")
    require(variant in {"enabled", "bracket", "medium", "risk", "disabled", "original", "f3"}, "unknown toggle arm")
    year, cost = int(raw_year), int(raw_cost)
    comparison = global_results.get((year, cost))
    require(comparison is not None or variant in {"bracket", "medium", "risk", "f3"}, "control requires published AB_GLOBAL metrics")
    plan_path, base_book = contract(year, args.inputs, args.evidence)
    root = plan_path.parent
    plan = json.loads(plan_path.read_text())
    require(plan["schema"] == "CP220F4C_PLAN_V1" and plan["runtime_dll_sha256"] == F4C_DLL,
            "unexpected replay contract")
    for name, digest in plan["locked_files"].items():
        require(sha(locked_input_path(root, name)) == digest, "input integrity: " + name)
    f3_balance = comparison["F3"] if comparison else plan["expected_f3_balance"][str(cost)]
    book_digest = sha(base_book)
    require(book_digest == PILOT_ORIGINAL.get(year, plan.get("original_book_sha256") or REBUILT_BOOK_LOCKS.get(year)),
            "original F3 shadow book identity")
    cohort = next(c for c in plan["cohorts"] if c["id"] == f"Y{year}_C100")
    require(cohort["capital"] == 100, "unexpected actual capital")
    profile = cohort["profiles"]["I"]
    inputs = cohort["inputs"]
    config_id = cohort["profile_ids"]["I"]
    f3_control = variant == "f3"
    runtime = args.original if variant in {"f3", "original"} else args.runtime
    enabled = variant in {"enabled", "bracket", "medium", "risk"}
    run_dir = args.output / str(year) / str(cost) / variant
    run_dir.mkdir(parents=True, exist_ok=True)
    receipt = run_dir / f"{config_id}_B_cost{cost}.json.gz"
    accepted = run_dir / "accepted.json"
    identity = {
        "year": year, "end_year": cohort["end_year"], "cost": cost, "variant": variant,
        "cohort_sha256": None if f3_control else GLOBAL_BOOK, "base_book_sha256": book_digest,
        "plan_sha256": sha(plan_path), "input_locks": plan["locked_files"],
        "runtime_dll_sha256": F4C_DLL if variant in {"f3", "original"} else args.dll_sha,
    }
    if accepted.exists():
        old = json.loads(accepted.read_text())
        require(old["identity"] == identity and old["receipt_sha256"] == sha(receipt),
                "an existing receipt has a different identity")
        return old
    if receipt.exists():
        require(args.verify_existing, "unaccepted receipt exists; inspect before retrying")
    env = {key: os.environ[key] for key in ENV_KEYS if key in os.environ}
    for key, value in {**cohort["common_env"], **profile["env"]}.items():
        if value.startswith(("dir:", "file:")):
            value = str(root / value.split(":", 1)[1])
        env[key] = value
    env.update(BTC_INPUT=str(root / inputs["btc"]), MACRO_DATA=str(root / inputs["macro"]),
               SEED_DATA=str(root / inputs["seed_dir"]), RESEARCH_CONFIGS=str(root / profile["file"]),
               RESEARCH_COST=str(cost), RESEARCH_PATH="B", RESEARCH_CP220F_GROWTH="1",
               RESEARCH_CP220F_MATCH_ALL="1", CP201_SHADOW_FILE=str(base_book),
               CP220F_SHADOW_SHA256=book_digest, RESEARCH_CP220F4_PAIRWISE="1",
               RESEARCH_CP220F4_COHORT="1", CP220F4_COHORT_FILE=str(args.cohort),
               CP220F4_COHORT_SHA256=GLOBAL_BOOK)
    if f3_control:
        for key in ("RESEARCH_CP220F4_PAIRWISE", "RESEARCH_CP220F4_COHORT", "CP220F4_COHORT_FILE", "CP220F4_COHORT_SHA256"):
            env.pop(key)
    if enabled:
        env["RESEARCH_CP220_F3_EPISODE_GUARD"] = "1"
    if variant in {"bracket", "medium", "risk"}:
        env["RESEARCH_CP220_F3_EPISODE_SCALE_SUPPORT"] = "1"
    if variant in {"medium", "risk"}:
        env["RESEARCH_CP220_F3_EPISODE_MEDIUM_ANCHOR"] = "1"
    if variant == "risk":
        env["RESEARCH_CP220_F3_DD_HEADROOM"] = "1"
    command = [str(runtime / "NovemberReplay"), str(root / inputs["xau"]), str(root / inputs["eur"]),
               str(run_dir / "out.json"), "annual", str(year), str(cohort["end_year"])]
    if not receipt.is_file():
        print(f"START {arm}", flush=True)
        with (run_dir / "native.log").open("a") as log:
            run_native(command, env=env, stdout=log, stderr=subprocess.STDOUT)
    else:
        print(f"VERIFY EXISTING {arm}", flush=True)
    result = read_receipt(receipt)
    summary, selector = result["Summary"], result["CP220F"]
    config = summary["cfg"]
    require(config["Name"] == config_id + "_B" and config["Cost"] == cost
            and config["Leverage"] == 200 and not config["Adverse"], "replay identity")
    require(summary["TotalContributions"] == 100 and not result["CashFlows"], "actual wallet changed")
    require(timestamp(summary["ActualCutoff"]) == timestamp(cohort["cutoff_utc"]), "cutoff mismatch")
    require(summary["OpenPositions"] == summary["ErrorCount"] == summary["TerminalForcedCloses"] == 0
            and not summary["AccountingBlock"] and not summary["Quarantined"]
            and not result["Open"] and not result["Errors"] and summary["ClockMonotonic"],
            "terminal integrity")
    require(selector["Enabled"] and selector["PairwiseEnabled"] == (not f3_control)
            and selector["CohortEnabled"] == (not f3_control) and selector["MatchAll"]
            and selector["CohortHash"] == (None if f3_control else GLOBAL_BOOK)
            and selector["Hash"] == book_digest and selector.get("EpisodeGuardEnabled", False) == enabled
            and selector.get("EpisodeScaleSupportEnabled", False) == (variant in {"bracket", "medium", "risk"})
            and selector.get("EpisodeMediumAnchorEnabled", False) == (variant in {"medium", "risk"}),
            "selector toggle identity")
    risk_audit = result["ResearchAdmissionAudit"]
    require(risk_audit.get("HeadroomEnabled", False) == (variant == "risk"), "headroom feature identity")
    balance = summary["EndingBalance"]
    residuals = {
        "basket": abs(100 + sum(t["Pnl"] for t in result["Ledger"]) - balance),
        "order": abs(100 + sum(t["NetProfit"] for t in result["OrderLedger"]) - balance),
    }
    require(max(residuals.values()) <= max(1e-6, abs(balance) * 1e-10), "ledger residual")
    flips = selector["Switches"]
    require(all(timestamp(e["Known"]).date() < timestamp(s["At"]).date()
                for s in flips for e in s["Evidence"]), "nonprior shadow mark")
    blocks = selector.get("EpisodeGuardRejections", [])
    require(all(timestamp(b["WalletBirth"]) < timestamp(b["CohortBirth"])
                and timestamp(b["EpisodeStart"]).date() < timestamp(b["PriorFlatAt"]).date()
                < timestamp(b["At"]).date() and b["PriorFlatBalance"] > b["EpisodeStartBalance"] > 0
                for b in blocks), "invalid incumbent rejection")
    metrics = {
        "balance": balance, "dd": summary["MaxEquityDDPct"], "margin": summary["MaxObservedMarginPct"],
        "baskets": summary["Baskets"], "switches": len(flips), "cohort_switches": selector["CohortSwitches"],
    }
    if f3_control:
        require(abs(balance - f3_balance) <= max(1e-6, abs(f3_balance) * 1e-10), "F3 archived endpoint mismatch")
    elif not enabled:
        require(all(metrics[key] == comparison[key] for key in metrics), "AB_GLOBAL control mismatch")
    row = {"identity": identity, **metrics, "f3_balance": f3_balance,
           "published_ab_global": {key: comparison[key] for key in metrics} if comparison else None,
           "receipt_sha256": sha(receipt), "finance_trace_sha256":
               {key: subset_digest(result[key]) for key in PARITY_FIELDS},
           "ledger_residuals": residuals, "cutoff": summary["ActualCutoff"],
           "risk_headroom_checks": risk_audit.get("HeadroomChecks", 0),
           "guard_rejections": len(blocks), "first_guard_rejection": blocks[0] if blocks else None,
           "first_switch": flips[0] if flips else None,
           "evaluations": selector["Evaluations"], "missing": selector["Missing"],
           "rejection_reasons": selector.get("RejectionReasons")}
    atomic(accepted, row)
    print(f"DONE {arm} {balance:.12g} DD={metrics['dd']:.4f} blocked={len(blocks)}", flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "evidence", "runtime", "original", "cohort", "global-results", "output"):
        parser.add_argument("--" + name, type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--dll-sha", required=True)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--verify-existing", action="store_true", help="validate an explicitly selected completed but unaccepted receipt")
    parser.add_argument("arms", nargs="+")
    args = parser.parse_args()
    published = json.loads(args.global_results.read_text())
    require(published["runtime_sha256"] == F4C_DLL
            and published["cohort_sha256"] == sha(args.cohort) == GLOBAL_BOOK, "AB_GLOBAL identity")
    global_results = {(r["start"], r["cost"]): r for r in published["rows"]}
    validate_runtime(args.runtime, args.dll_sha)
    if any(arm.startswith(("original:", "f3:")) for arm in args.arms):
        validate_runtime(args.original, F4C_DLL)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(lambda arm: run_trial(args, arm, global_results), dict.fromkeys(args.arms)))


if __name__ == "__main__":
    main()
