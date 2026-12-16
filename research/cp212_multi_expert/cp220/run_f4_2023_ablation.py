#!/usr/bin/env python3
"""Run locked F4 historical ablation after accepted native cohort evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor

from native_replay_process import run_native
import gzip
import json
import os
from pathlib import Path
import subprocess

from build_f4_cohort_book import build, require, sha, timestamp
from rebuild_f3_shadow_book import ORIGINAL_2023

F3_DLL = "ad732a4fec6b20406f92df41deb5686bca73281456bf67b33a5c453b90639a3e"
F3_EXPECTED = {1: 509.4677691002404, 2: 259.0889991937653}
PARITY_FIELDS = ("Ledger", "OrderLedger", "CashLedger", "EquityCurve", "Monthly", "Annual")
ENV_KEYS = ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "DOTNET_ROOT",
            "DOTNET_GCHeapHardLimit", "DOTNET_gcServer", "DOTNET_PROCESSOR_COUNT")


def atomic(path, value):
    partial = path.with_suffix(".tmp")
    partial.write_text(json.dumps(value, indent=2) + "\n")
    partial.replace(path)


def read_receipt(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def validate_runtime(runtime, expected):
    require(sha(runtime / "NovemberReplay.dll") == expected, "runtime DLL identity")
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=runtime, check=True)


def main(plan_path, manifest, original_book, runtime, out, *,
         year=2023, jobs=1, legacy_runtime=None, controls_only=False,
         cross_wallet_runtime=None, cross_wallet_dll_sha256=None, transfer_manifest=None,
         selected_arms=None, risk_edge_runtime=None, risk_edge_dll_sha256=None,
         horizon_confirm_runtime=None, horizon_confirm_dll_sha256=None):
    root = plan_path.parent
    plan = json.loads(plan_path.read_text())
    require(plan["schema"] == "CP220F4C_PLAN_V1", "plan schema")
    require(manifest is not None or controls_only, "full ablation requires cohort manifest")
    require(not selected_arms or not (controls_only or legacy_runtime or cross_wallet_runtime),
            "selected arms cannot be combined with a runtime parity experiment")
    require(not (risk_edge_runtime and horizon_confirm_runtime), "isolate F4F and F4G experiments")
    if risk_edge_runtime or horizon_confirm_runtime:
        candidate_runtime = risk_edge_runtime or horizon_confirm_runtime
        candidate_dll = risk_edge_dll_sha256 if risk_edge_runtime else horizon_confirm_dll_sha256
        require(cross_wallet_runtime and candidate_dll and not selected_arms
                and not controls_only and not legacy_runtime and year in (2024, 2025)
                and bool(transfer_manifest) == (year == 2025),
                "candidate pilot requires pinned F4E and candidate runtimes and exact 2024/2025 design")
        require(candidate_dll != cross_wallet_dll_sha256, "distinct candidate runtime")
        validate_runtime(candidate_runtime, candidate_dll)
    plan_sha = sha(plan_path)
    original_sha = sha(original_book)
    manifest_sha = None
    if manifest is not None:
        native = json.loads(manifest.read_text())
        manifest_sha = sha(manifest)
        require(native["schema"] == "CP220F4C_NATIVE_COHORT_V1"
                and native["plan_sha256"] == plan_sha, "plan/manifest mismatch")
    expected_book = ORIGINAL_2023 if year == 2023 else plan.get("original_book_sha256")
    require(expected_book is None or original_sha == expected_book, "original F3 book SHA mismatch")
    f3_expected = F3_EXPECTED if year == 2023 else {
        int(cost): value for cost, value in plan.get("expected_f3_balance", {}).items()
    }
    validate_runtime(runtime, plan["runtime_dll_sha256"])
    if legacy_runtime:
        validate_runtime(legacy_runtime, F3_DLL)
    if cross_wallet_runtime:
        require(not controls_only and cross_wallet_dll_sha256, "candidate needs its pinned DLL hash")
        validate_runtime(cross_wallet_runtime, cross_wallet_dll_sha256)
    for rel, digest in plan["locked_files"].items():
        path = (root / rel).resolve()
        require(path.is_relative_to(root) and path.is_file() and sha(path) == digest,
                "locked input " + rel)

    primary_id = f"Y{year}_C100"
    if transfer_manifest:
        require(not controls_only and manifest is not None,
                "cohort transfer is an independent adaptive ablation")
        wider = json.loads(transfer_manifest.read_text())
        require(wider["schema"] == "CP220F4C_NATIVE_COHORT_V1", "transfer manifest schema")
        wider_plan_file = transfer_manifest.parent / wider["plan"]
        require(sha(wider_plan_file) == wider["plan_sha256"], "transfer plan hash")
        wider_plan = json.loads(wider_plan_file.read_text())
        require(wider_plan["runtime_dll_sha256"] == plan["runtime_dll_sha256"], "transfer runtime identity")
        spec = next(x for x in plan["cohorts"] if x["id"] == primary_id)
        primary = next(x for x in wider_plan["cohorts"] if x["id"] == primary_id)
        require(spec == primary, "transfer changed the primary cohort")
        local_record = next(x for x in native["cohorts"] if x["id"] == primary_id)
        transferred_record = next(x for x in wider["cohorts"] if x["id"] == primary_id)
        require(all(local_record["arms"][m][c]["receipt_sha256"]
                    == transferred_record["arms"][m][c]["receipt_sha256"]
                    for m in ("I", "X", "M") for c in ("1", "2")), "transfer changed native primary receipts")
        manifest = transfer_manifest
        manifest_sha = sha(manifest)

    out.mkdir(parents=True, exist_ok=True)
    pair, cohort, book_audit = (out / name for name in ("pairwise.csv", "cohort.csv", "book_audit.json"))
    audit = {}
    if not controls_only:
        if book_audit.exists():
            audit = json.loads(book_audit.read_text())
            require(audit["manifest_sha256"] == manifest_sha and audit["primary_id"] == primary_id
                    and audit["pairwise_book_sha256"] == sha(pair)
                    and audit["cohort_book_sha256"] == sha(cohort), "resume book identity")
        else:
            audit = build(manifest, pair, cohort, primary_id)
            audit.update(manifest_sha256=manifest_sha, primary_id=primary_id)
            atomic(book_audit, audit)
    cohort_plan = next(c for c in plan["cohorts"] if c["id"] == primary_id)
    require(cohort_plan["capital"] == 100 and timestamp(cohort_plan["birth_utc"]).year == year,
            "main wallet identity")
    profile = cohort_plan["profiles"]["I"]
    inputs = cohort_plan["inputs"]
    config_id = cohort_plan["profile_ids"]["I"]
    variants = [
        ("F3_CONTROL", original_book, False, False),
        ("EXPANDED_BOOK_CONTROL", pair, False, False),
        ("A_ORIGINAL", original_book, True, False),
        ("A_EXPANDED", pair, True, False),
        ("B_ORIGINAL", original_book, False, True),
        ("AB_EXPANDED", pair, True, True),
    ]

    def run(task):
        name, book, use_a, use_b, cost = task
        risk_candidate = name in ("RISK_EDGE_DISABLED_CONTROL", "RISK_EDGE_ENABLED")
        risk_edge = name == "RISK_EDGE_ENABLED"
        horizon_candidate = name in ("HORIZON_CONFIRM_DISABLED_CONTROL", "HORIZON_CONFIRM_ENABLED")
        horizon_confirm = name == "HORIZON_CONFIRM_ENABLED"
        cross_wallet = risk_candidate or horizon_candidate or name in ("CROSS_WALLET_EXPANDED", "CROSS_WALLET_TRANSFER")
        candidate = cross_wallet or name in ("CROSS_WALLET_DISABLED_CONTROL", "CROSS_WALLET_TRANSFER_CONTROL")
        if risk_candidate:
            executable, dll_sha = risk_edge_runtime, risk_edge_dll_sha256
        elif horizon_candidate:
            executable, dll_sha = horizon_confirm_runtime, horizon_confirm_dll_sha256
        elif candidate:
            executable, dll_sha = cross_wallet_runtime, cross_wallet_dll_sha256
        elif name == "FROZEN_F3":
            executable, dll_sha = legacy_runtime, F3_DLL
        else:
            executable, dll_sha = runtime, plan["runtime_dll_sha256"]
        dest = out / name / str(cost)
        dest.mkdir(parents=True, exist_ok=True)
        receipt = dest / f"{config_id}_B_cost{cost}.json.gz"
        accepted = dest / "accepted.json"
        identity = {
            "plan_sha256": plan_sha,
            "manifest_sha256": None if name in ("F3_CONTROL", "FROZEN_F3") else manifest_sha,
            "book_sha256": original_sha if book == original_book else audit["pairwise_book_sha256"],
            "cohort_sha256": audit["cohort_book_sha256"] if use_b else None,
            "runtime_dll_sha256": dll_sha,
            "variant": name,
            "start": year,
            "cost": cost,
        }
        if accepted.exists():
            row = json.loads(accepted.read_text())
            require(row["identity"] == identity and row["receipt_sha256"] == sha(receipt),
                    "resume receipt identity")
            return row, receipt

        require(not receipt.exists(), "unaccepted receipt exists; inspect and isolate before retry")
        env = {k: os.environ[k] for k in ENV_KEYS if k in os.environ}
        for k, v in {**cohort_plan["common_env"], **profile["env"]}.items():
            env[k] = str(root / v[4:]) if v.startswith("dir:") else (
                str(root / v[5:]) if v.startswith("file:") else v)
        env.update(BTC_INPUT=str(root / inputs["btc"]), MACRO_DATA=str(root / inputs["macro"]),
                   SEED_DATA=str(root / inputs["seed_dir"]), RESEARCH_CONFIGS=str(root / profile["file"]),
                   RESEARCH_COST=str(cost), RESEARCH_PATH="B", RESEARCH_CP220F_GROWTH="1",
                   RESEARCH_CP220F_MATCH_ALL="1", CP201_SHADOW_FILE=str(book),
                   CP220F_SHADOW_SHA256=identity["book_sha256"])
        if use_a:
            env["RESEARCH_CP220F4_PAIRWISE"] = "1"
        if use_b:
            env.update(RESEARCH_CP220F4_COHORT="1", CP220F4_COHORT_FILE=str(cohort),
                       CP220F4_COHORT_SHA256=identity["cohort_sha256"])
        if cross_wallet:
            env["RESEARCH_CP220F4_CROSS_WALLET"] = "1"
        if risk_edge:
            env["RESEARCH_CP220F4_RISK_EDGE"] = "1"
        if horizon_confirm:
            env["RESEARCH_CP220F4_HORIZON_CONFIRM"] = "1"
        command = [str(executable / "NovemberReplay"), str(root / inputs["xau"]),
                   str(root / inputs["eur"]), str(dest / "out.json"),
                   "annual", str(year), str(cohort_plan["end_year"])]
        with (dest / "native.log").open("a") as stream:
            run_native(command, stdout=stream, stderr=subprocess.STDOUT, env=env)

        r = read_receipt(receipt)
        s, selector = r["Summary"], r["CP220F"]
        require(s["cfg"]["Name"] == config_id + "_B" and s["cfg"]["Cost"] == cost
                and s["cfg"]["Leverage"] == 200 and not s["cfg"]["Adverse"], "native replay identity")
        require(s["TotalContributions"] == 100 and not r["CashFlows"], "actual wallet changed")
        require(timestamp(s["ActualCutoff"]) == timestamp(cohort_plan["cutoff_utc"]), "cutoff")
        require(s["OpenPositions"] == s["ErrorCount"] == s["TerminalForcedCloses"] == 0
                and not s["AccountingBlock"] and not s["Quarantined"]
                and not r["Open"] and not r["Errors"], "terminal integrity")
        require(selector["Enabled"] and selector.get("PairwiseEnabled", False) == use_a
                and selector.get("CohortEnabled", False) == use_b
                and selector.get("CrossWalletEnabled", False) == cross_wallet
                and selector.get("RiskEdgeEnabled", False) == risk_edge
                and selector.get("HorizonConfirmEnabled", False) == horizon_confirm, "selector flag identity")
        if risk_candidate:
            require("RiskEdgeEnabled" in selector, "F4F runtime flag receipt missing")
        if horizon_candidate:
            require("HorizonConfirmEnabled" in selector, "F4G runtime flag receipt missing")
        residual = abs(100 + sum(t["Pnl"] for t in r["Ledger"]) - s["EndingBalance"])
        order_residual = abs(100 + sum(t["NetProfit"] for t in r["OrderLedger"]) - s["EndingBalance"])
        tolerance = max(1e-6, abs(s["EndingBalance"]) * 1e-10)
        require(max(residual, order_residual) <= tolerance, "basket or order ledger residual")
        if cost in f3_expected and name in ("F3_CONTROL", "FROZEN_F3"):
            require(abs(s["EndingBalance"] - f3_expected[cost]) <= max(1e-6, abs(f3_expected[cost]) * 1e-10),
                    "F3 endpoint parity failed; stop all challengers")
        row = {
            "identity": identity, "receipt_sha256": sha(receipt), "balance": s["EndingBalance"],
            "dd": s["MaxEquityDDPct"], "margin": s["MaxObservedMarginPct"], "baskets": s["Baskets"],
            "ledger_residual": residual, "order_ledger_residual": order_residual, "selector": selector,
        }
        atomic(accepted, row)
        print(year, name, cost, row["balance"], flush=True)
        return row, receipt

    if selected_arms:
        if transfer_manifest:
            require((out / "frozen_parity.json").exists(), "transfer requires verified original financial control")
        available = {f"{variant[0]}:{cost}": (*variant, cost) for variant in variants for cost in (1, 2)}
        require(all(arm in available for arm in selected_arms), "unknown arm; use VARIANT:1 or VARIANT:2")
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for _ in pool.map(run, [available[arm] for arm in dict.fromkeys(selected_arms)]):
                pass
        return

    if cross_wallet_runtime:
        if transfer_manifest:
            require((out / "frozen_parity.json").exists(), "transfer requires verified original financial control")
            base = ("B_TRANSFER", original_book, False, True)
            control = ("CROSS_WALLET_TRANSFER_CONTROL", original_book, False, True)
            contender = ("CROSS_WALLET_TRANSFER", original_book, False, True)
        else:
            base = variants[-1]
            control = ("CROSS_WALLET_DISABLED_CONTROL", pair, True, True)
            contender = ("CROSS_WALLET_EXPANDED", pair, True, True)
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            comparable = [(*base, cost) for cost in (1, 2)]
            previous_controls = list(pool.map(run, comparable))
            candidate_controls = list(pool.map(run, [(*control, cost) for cost in (1, 2)]))
            parity = {}
            for cost, ((new_record, new_path), (old_record, old_path)) in enumerate(
                    zip(candidate_controls, previous_controls, strict=True), 1):
                new, old = read_receipt(new_path), read_receipt(old_path)
                parity[cost] = {key: new[key] == old[key] for key in PARITY_FIELDS}
                parity[cost]["EndingBalance"] = new_record["balance"] == old_record["balance"]
                require(all(parity[cost].values()), f"candidate disabled parity failed on cost {cost}")
            challengers = list(pool.map(run, [(*contender, cost) for cost in (1, 2)]))
        atomic(out / "cross_wallet_terminal.json", {
            "native_f4c_financial_trace_parity": parity,
            "rows": [row for row, _ in candidate_controls + challengers],
        })
        if risk_edge_runtime or horizon_confirm_runtime:
            experiment = "RISK_EDGE" if risk_edge_runtime else "HORIZON_CONFIRM"
            prefix = experiment.lower()
            # Validate the already accepted F4E positive and negative pilot endpoints.
            expected = {2024: (32444.264229523174, 27317.769428364725),
                        2025: (88.26028195345626, 79.55224000727947)}[year]
            require(all(abs(row["balance"] - target) <= max(1e-6, abs(target)*1e-10)
                        for (row, _), target in zip(challengers, expected, strict=True)),
                    "F4E frozen pilot endpoint mismatch")
            _, book, use_a, use_b = contender
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                disabled = list(pool.map(run, [(experiment + "_DISABLED_CONTROL", book, use_a, use_b, c)
                                              for c in (1, 2)]))
                risk_parity = {}
                for cost, ((new_row, new_path), (old_row, old_path)) in enumerate(
                        zip(disabled, challengers, strict=True), 1):
                    new, old = read_receipt(new_path), read_receipt(old_path)
                    risk_parity[cost] = {key: new[key] == old[key] for key in PARITY_FIELDS}
                    risk_parity[cost]["EndingBalance"] = new_row["balance"] == old_row["balance"]
                    risk_parity[cost]["Switches"] = new["CP220F"]["Switches"] == old["CP220F"]["Switches"]
                    require(all(risk_parity[cost].values()), f"{experiment} disabled parity failed at {cost}x")
                atomic(out / (prefix + "_disabled_parity.json"), {
                    "status": "DISABLED_PARITY_PASS_ACTIVE_UNCONFIRMED", "start": year,
                    ("f4e_disabled_" + prefix + "_parity"): risk_parity,
                    "rows": [row for row, _ in challengers + disabled],
                })
                enabled = list(pool.map(run, [(experiment + "_ENABLED", book, use_a, use_b, c)
                                             for c in (1, 2)]))
            comparisons = []
            for cost, ((new, _), (old, _)) in enumerate(zip(enabled, challengers, strict=True), 1):
                comparisons.append({
                    "cost": cost, "f4e_balance": old["balance"], "f4f_balance": new["balance"],
                    "delta_usd": new["balance"] - old["balance"], "dd": new["dd"],
                    "margin": new["margin"], "baskets": new["baskets"],
                    "non_regression": new["balance"] >= old["balance"],
                    "strict_growth": new["balance"] > old["balance"],
                    "risk_pass": new["dd"] < 60 and new["margin"] <= 50,
                })
            atomic(out / (prefix + "_terminal.json"), {
                "status": "PILOT_COMPLETE_NOT_PRODUCTION_QUALIFIED", "start": year,
                ("f4e_disabled_" + prefix + "_parity"): risk_parity,
                "comparisons": comparisons,
                "rows": [row for row, _ in challengers + disabled + enabled],
                "paired_non_regression": all(c["non_regression"] and c["risk_pass"] for c in comparisons),
                "paired_growth": all(c["strict_growth"] and c["risk_pass"] for c in comparisons),
            })
        return

    if transfer_manifest:
        require((out / "frozen_parity.json").exists(), "transfer requires verified original financial control")
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            controls = list(pool.map(run, [(*variants[0], cost) for cost in (1, 2)]))
            challenger = ("B_TRANSFER", original_book, False, True)
            transfers = list(pool.map(run, [(*challenger, cost) for cost in (1, 2)]))
        atomic(out / "transfer_terminal.json", {
            "status": "TRANSFER_COMPLETE", "manifest_sha256": manifest_sha,
            "rows": [row for row, _ in controls + transfers],
        })
        return

    rows = []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        controls = list(pool.map(run, [(*variants[0], cost) for cost in (1, 2)]))
        parity = {}
        if legacy_runtime:
            frozen = list(pool.map(run, [("FROZEN_F3", original_book, False, False, cost)
                                         for cost in (1, 2)]))
            for cost, control, baseline in zip((1, 2), controls, frozen, strict=True):
                c, f = read_receipt(control[1]), read_receipt(baseline[1])
                parity[cost] = {key: c[key] == f[key] for key in PARITY_FIELDS}
                parity[cost]["EndingBalance"] = c["Summary"]["EndingBalance"] == f["Summary"]["EndingBalance"]
                require(all(parity[cost].values()), f"frozen F3 financial trace parity failed: {parity[cost]}")
            atomic(out / "frozen_parity.json", parity)
        rows.extend(row for row, _ in controls)
        if not controls_only:
            for row, _ in pool.map(run, [(*variant, cost) for variant in variants[1:] for cost in (1, 2)]):
                rows.append(row)
                atomic(out / "progress.json", {"completed": len(rows), "planned": 12, "rows": rows})
    atomic(out / "terminal.json", {
        "status": "CONTROLS_COMPLETE" if controls_only else "ABLATION_COMPLETE",
        "start": year, "cutoff": cohort_plan["cutoff_utc"], "frozen_runtime_parity": parity,
        "rows": rows,
        "limitations": ["partial historical window", "2024 uses the controlled common price prefix",
                        "MC deferred during research"],
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("plan", "original-book", "runtime", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--legacy-runtime", type=Path)
    parser.add_argument("--year", type=int, default=2023)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--cross-wallet-runtime", type=Path)
    parser.add_argument("--cross-wallet-dll-sha256")
    parser.add_argument("--transfer-manifest", type=Path)
    parser.add_argument("--risk-edge-runtime", type=Path)
    parser.add_argument("--risk-edge-dll-sha256")
    parser.add_argument("--horizon-confirm-runtime", type=Path)
    parser.add_argument("--horizon-confirm-dll-sha256")
    parser.add_argument("--select", nargs="+", metavar="VARIANT:COST")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    main(args.plan.resolve(), args.manifest.resolve() if args.manifest else None, args.original_book.resolve(),
         args.runtime.resolve(), args.out.resolve(), year=args.year, jobs=args.jobs,
         legacy_runtime=args.legacy_runtime.resolve() if args.legacy_runtime else None,
         controls_only=args.controls_only,
         cross_wallet_runtime=args.cross_wallet_runtime.resolve() if args.cross_wallet_runtime else None,
         cross_wallet_dll_sha256=args.cross_wallet_dll_sha256,
         transfer_manifest=args.transfer_manifest.resolve() if args.transfer_manifest else None,
         selected_arms=args.select,
         risk_edge_runtime=args.risk_edge_runtime.resolve() if args.risk_edge_runtime else None,
         risk_edge_dll_sha256=args.risk_edge_dll_sha256,
         horizon_confirm_runtime=args.horizon_confirm_runtime.resolve() if args.horizon_confirm_runtime else None,
         horizon_confirm_dll_sha256=args.horizon_confirm_dll_sha256)
