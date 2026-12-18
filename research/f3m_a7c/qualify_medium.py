#!/usr/bin/env python3
"""Run one historical Medium window against 18 native wallets in the same process."""
import argparse
from datetime import datetime, timedelta, timezone
import gzip
from itertools import islice, product
import json
import os
from pathlib import Path
import subprocess
import sys

RESEARCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RESEARCH / "f3m_a7"))
from qualify_historical_lifecycle import FLAGS, LOCKS, PROFILE, sha, stage_price, verify

ARCHIVE = RESEARCH / "cp212_multi_expert" / "CP220F4C_HISTORICAL_PILOT_20261216"
F3_CONTINUOUS = ARCHIVE.parent / "CP220F3_FINAL_20261215" / "EXT_2012_RESULTS.json"
PRICE_NAMES = ("xau.csv", "eur.csv", "btc.csv")


def read_json(path):
    return json.loads(path.read_text())


def read_receipt(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def instant(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def source_contract(year, continuous):
    if continuous:
        full = read_json(RESEARCH / "f3m_a4" / "A4_RECOVERY_AND_CONTROL_REPORT.json")["recovery"]["continuous"]
        return {"end": 2026, "cutoff_utc": "2026-10-09T20:59:00Z",
                "input_sha256": {name: full[name.removesuffix(".csv")]["sha256"] for name in PRICE_NAMES}}
    if year in (2023, 2024):
        return {"end": 2026, "warmup": 2020, "cutoff_utc": "2026-10-09T20:59:00Z", "input_sha256": LOCKS}
    return read_json(ARCHIVE / "ROLLING_INPUT_LOCK_AUDIT.json")[str(year)]


def prices(args, contract):
    result = {}
    for name in PRICE_NAMES:
        expected = contract["input_sha256"][name]
        src = args.canonical / name
        if args.continuous:
            result[name] = src
            verify(src, expected)
            continue
        if args.shared_prices:
            dst = args.shared_prices / name
            verify(dst, expected)
            result[name] = dst
            continue
        directory = getattr(args, "staging_directory", None) or args.output
        directory.mkdir(parents=True, exist_ok=True)
        dst = directory / name
        if name == "btc.csv" and expected == "14489ebc311c8a4279c2be105ad04c2fcaa332760c201347b447bc9f4f6de567":
            with src.open("rb") as rows, dst.open("wb") as target:
                target.writelines(islice(rows, 44641))
        else:
            stage_price(src.open("rb"), dst, contract["warmup"], contract["end"], contract["cutoff_utc"])
        verify(dst, expected)
        result[name] = dst
    return result


def supplemental_cohorts(args, contract):
    oldest = max(2012, int(contract.get("warmup", 2012)), args.year - 2)
    oldest_only = args.compact_cohorts or args.cohort_drought_gate or args.warm_start_recovery
    older_years = range(oldest, min(oldest + 1, args.year) if oldest_only else args.year)
    birthdays = {year: {100} for year in older_years}
    if args.year < contract["end"]:
        birthdays[args.year + 1] = {500} if args.compact_cohorts else {100, 500, 2500}
    return birthdays


def build_manifest(args, contract):
    series = prices(args, contract)
    if args.yield_vintage_dir:
        from vintage_xau_admission import rewrite
        derived = args.output / "xau-vintage-yield.csv"
        vintage_audit = rewrite(series["xau.csv"], derived, args.yield_vintage_dir, verify)
        (args.output / "XAU_VINTAGE_INPUT_AUDIT.json").write_text(json.dumps(vintage_audit, indent=2) + "\n")
        series["xau.csv"] = derived
    elif args.neutral_xau_admission:
        neutral = args.output / "xau-neutral.csv"
        with series["xau.csv"].open("rb") as source, neutral.open("wb") as target:
            header = next(source)
            if not header.rstrip().endswith(b",buy_ok,sell_ok"):
                raise ValueError("Unexpected XAU admission schema")
            target.write(header)
            for line in source:
                target.write(line.rsplit(b",", 2)[0] + b",1,1\n")
        series["xau.csv"] = neutral
    root = RESEARCH / "rizan_v8_unified_20261205"
    raw = RESEARCH / "rizan_v7_20261204" / "cp17" / "source15" / "profile.json"
    risk = root / "cp117_frozen" / "profile.json"
    seed = args.output / "native-seed-input.json"
    seed.write_text(json.dumps({"Xau": str(args.canonical / "xau.csv"),
                               "Eur": str(args.canonical / "eur.csv"),
                               "RawProfile": str(raw), "RiskProfile": str(risk)}))
    config = root / "caae" / "cp136a_frozen" / "profile.json"
    verify(config, PROFILE)
    origin = read_json(config)[0]
    macro = args.output / "macro-off.json"
    macro.write_bytes(b"[]\n")
    manifest = {"Xau": str(series["xau.csv"]), "Eur": str(series["eur.csv"]), "Btc": str(series["btc.csv"]),
                "Start": args.year, "End": contract["end"], "NativeSeedInput": str(seed), "Arms": [], "Medium": []}
    if args.shadow_workers != 1:
        manifest["ShadowWorkers"] = args.shadow_workers
    settings = dict(FLAGS, MACRO_DATA=str(macro), RESEARCH_F3M_ROUTER_STREAM="1")
    for mode in "IXM":
        profile = dict(origin, Id=f"F4C_{args.year}_{mode}", Year=args.year, EndYear=contract["end"])
        if mode == "X":
            profile.update(Seed=None, EarlyMask=2, EarlyThreshold=1e100)
        elif mode == "M":
            profile.update(Seed=None, EarlyMask=5, EarlyThreshold=1000)
        path = args.output / f"{mode}.json"
        path.write_text(json.dumps([profile], indent=2) + "\n")
        donor = dict(settings)
        if mode == "I":
            donor["RESEARCH_F3M_CAAE_XAU"] = str(args.canonical / "xau.csv")
        for capital, cost in product((100, 500, 2500), (1, 2)):
            arm = dict(donor, CP220F4_REFERENCE_ONLY="1", CP220F4_SHADOW_CAPITAL=str(capital),
                       RESEARCH_COST=str(cost))
            manifest["Arms"].append({"Id": f"{mode}-{capital}-{cost}", "Profile": str(path), "Settings": arm})
        if mode == "I":
            for cost in (1, 2):
                main = dict(donor, RESEARCH_COST=str(cost), RESEARCH_CP220F_GROWTH="1",
                            RESEARCH_CP220F_MATCH_ALL="1", RESEARCH_CP220F4_PAIRWISE="1",
                            RESEARCH_CP220F4_COHORT="1", RESEARCH_CP220_F3_EPISODE_GUARD="1",
                            RESEARCH_CP220_F3_EPISODE_SCALE_SUPPORT="1",
                            RESEARCH_CP220_F3_EPISODE_MEDIUM_ANCHOR="1")
                if args.dwell_days != 7:
                    main["RESEARCH_F3M_DWELL_DAYS"] = str(args.dwell_days)
                if args.episode_protection:
                    main["RESEARCH_F3M_GUARD_ALL_BIRTHS"] = "1"
                if args.cohort_drought_gate:
                    main["RESEARCH_F3M_COHORT_DROUGHT_GATE"] = "1"
                if args.warm_start_recovery:
                    main["RESEARCH_F3M_WARM_START_RECOVERY"] = "1"
                manifest["Medium"].append({"Id": f"Medium-{cost}", "Profile": str(path), "Settings": main})
    if args.cohort_births:
        # Paper accounts can earn experience before the main wallet starts. Once
        # started they keep compounding. Add a younger independent scale at the
        # first anniversary to restore evidence when mature donors diverge.
        for birth, capitals in supplemental_cohorts(args, contract).items():
            for mode in "IXM":
                path = args.output / f"{mode}-{birth}.json"
                profile = dict(read_json(args.output / f"{mode}.json")[0], Id=f"F4C_{birth}_{mode}", Year=birth)
                path.write_text(json.dumps([profile], indent=2) + "\n")
                for arm in tuple(manifest["Arms"]):
                    parts = arm["Id"].split("-")
                    if len(parts) == 3 and parts[0] == mode and int(parts[1]) in capitals:
                        manifest["Arms"].append(dict(arm, Id=f"{arm['Id']}-Y{birth}", Profile=str(path), BirthYear=birth))
    return manifest


def physical_cutoff(manifest):
    last = []
    for key in ("Xau", "Eur", "Btc"):
        with Path(manifest[key]).open("rb") as stream:
            stream.seek(-min(4096, stream.seek(0, os.SEEK_END)), os.SEEK_END)
            line = stream.read().splitlines()[-1]
        at = instant(line.split(b",", 1)[0].decode("ascii"))
        last.append(at if at.tzinfo else at.replace(tzinfo=timezone.utc))
    return min(min(last) + timedelta(minutes=1), datetime(manifest["End"] + 1, 1, 1, tzinfo=timezone.utc))


def main(args):
    if args.continuous and args.year != 2012:
        raise ValueError("Continuous replay starts in 2012")
    full = read_json(RESEARCH / "f3m_a4" / "A4_RECOVERY_AND_CONTROL_REPORT.json")["recovery"]["continuous"]
    for name in PRICE_NAMES:
        verify(args.canonical / name, full[name.removesuffix(".csv")]["sha256"])
    contract = source_contract(args.year, args.continuous)
    manifest_path = args.output / "wallet-manifest.json"
    runtime = args.runtime / "NovemberReplay.dll"
    output = args.output / "receipts"
    if args.review_existing:
        if args.yield_vintage_dir or args.neutral_xau_admission:
            raise ValueError("Review mode is reserved for the unchanged historical input contract")
        manifest = read_json(manifest_path)
        if manifest["Start"] != args.year or manifest["End"] != contract["end"]:
            raise ValueError("Existing manifest does not match the requested window")
        staged = args.staging_directory
        if staged and not (args.continuous or args.shared_prices):
            if any(Path(manifest[key]).parent != staged for key in ("Xau", "Eur", "Btc")):
                raise ValueError("Existing manifest requires its original temporary price directory")
            if not all((staged / name).is_file() for name in PRICE_NAMES):
                prices(args, contract)
        for key in ("Xau", "Eur", "Btc"):
            name = f"{key.lower()}.csv"
            verify(Path(manifest[key]), contract["input_sha256"][name])
        if f"HISTORICAL_WALLETS {len(manifest['Arms'])} FRAMES " not in (args.output / "native.log").read_text():
            raise ValueError("The previous native replay did not reach terminal output")
        supplied = {(arm["BirthYear"], int(arm["Settings"]["CP220F4_SHADOW_CAPITAL"]))
                    for arm in manifest["Arms"] if "BirthYear" in arm}
        planned = {(year, capital) for year, capitals in supplemental_cohorts(args, contract).items()
                   for capital in capitals} if args.cohort_births else set()
        if supplied != planned:
            raise ValueError("The reviewed run used a different cohort birth schedule")
        if manifest.get("ShadowWorkers", 1) != args.shadow_workers:
            raise ValueError("The reviewed run used a different shadow worker count")
        if {p.name for p in output.glob("*.json.gz")} != {a["Id"] + ".json.gz" for a in manifest["Arms"] + manifest["Medium"]}:
            raise ValueError("Incomplete terminal receipts")
    else:
        args.output.mkdir(parents=True, exist_ok=False)
        manifest = build_manifest(args, contract)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL") if key in os.environ}
        env.update(DOTNET_GCHeapHardLimit=f"{args.heap_mib * 1024**2:X}", DOTNET_gcServer="0")
        print(f"Start {args.year} through {contract['cutoff_utc']}", flush=True)
        with (args.output / "native.log").open("w") as log:
            subprocess.run([str(args.dotnet), str(runtime), "--f3m-a7b-wallets", str(manifest_path),
                            str(output)], check=True, env=env, stdout=log, stderr=subprocess.STDOUT)
    cutoff = physical_cutoff(manifest)

    exact = None
    if args.year == 2026 and not (args.neutral_xau_admission or args.yield_vintage_dir):
        proof = read_json(RESEARCH / "f3m_a7_native_growth" / "A7_NATIVE_WALLETS_PARITY.json")
        for r in proof["arms"]:
            verify(output / f"{r['mode']}-{r['initial']}-{r['cost']}.json.gz", r["native_receipt_sha256"])
        exact = len(proof["arms"])
    protected = read_json(ARCHIVE / "F3_MEDIUM_MATRIX_30_ROLLING_TERMINAL_20261217.json")
    prior = {r["cost"]: r for r in protected["rows"] if r["start"] == args.year} if not args.continuous else {}
    if args.continuous:
        archived_f3 = read_json(F3_CONTINUOUS)["adaptive"]
        prior = {r["cost"]: {"F3": r["EndingBalance"]} for entries in archived_f3 for r in entries if r["valid"]}
        if prior.keys() != {1, 2}:
            raise ValueError("Missing protected continuous F3 controls")
    evidence = read_json(output / "medium-evidence.json")
    rows = []
    for cost in (1, 2):
        path = output / f"Medium-{cost}.json.gz"
        receipt = read_receipt(path)
        summary, selector = receipt["Summary"], receipt["CP220F"]
        flags = ("Enabled", "AutonomousEvidence", "MatchAll", "PairwiseEnabled", "CohortEnabled",
                 "EpisodeGuardEnabled", "EpisodeScaleSupportEnabled", "EpisodeMediumAnchorEnabled")
        if not all(selector[k] for k in flags) or selector["Hash"] is not None:
            raise ValueError("Replay did not use the intended in-memory Medium policy")
        if f"; {args.dwell_days}d dwell, two evaluations;" not in selector["Policy"]:
            raise ValueError("Replay runtime did not report the requested confirmation dwell")
        if selector["Policy"].endswith(" | all-birth episode guard") != args.episode_protection:
            raise ValueError("Replay runtime did not report the requested episode protection")
        if selector["Policy"].endswith(" | younger cohort gated by 84-day evidence drought") != args.cohort_drought_gate:
            raise ValueError("Replay runtime did not report the requested cohort drought gate")
        if selector["Policy"].endswith(" | warm-start recovery with anniversary scale") != args.warm_start_recovery:
            raise ValueError("Replay runtime did not report the requested warm-start recovery")
        if summary["TotalContributions"] != 100 or receipt["CashFlows"] or not summary["ClockMonotonic"]:
            raise ValueError("Replay changed the initial wallet or rewound time")
        if instant(summary["ActualCutoff"]) != cutoff:
            raise ValueError(f"Unmatched final time: {summary['ActualCutoff']}")
        flips = selector["Switches"]
        for switch in flips:
            if any(instant(mark["Known"]).date() >= instant(switch["At"]).date() for mark in switch["Evidence"]):
                raise ValueError("The selector read same-day or future shadow marks")
        ending = summary["EndingBalance"]
        residual = abs(100 + sum(t["NetProfit"] for t in receipt["OrderLedger"]) - ending)
        if residual > max(1e-6, abs(ending) * 1e-10):
            raise ValueError("Order ledger does not reconcile with the main wallet")
        old = prior.get(cost, {})
        f3 = old.get("F3")
        frozen = old.get("balance")
        birth = instant(f"{args.year}-01-01T00:00:00Z")
        span = (instant(summary["ActualCutoff"]) - birth).total_seconds() / 86400
        rows.append({"cost": cost, "f3": f3, "medium_frozen": frozen, "candidate": ending,
                     "improvement_pct": 100 * (ending / frozen - 1) if frozen else None,
                     "floating_dd": summary["MaxEquityDDPct"], "max_margin": summary["MaxObservedMarginPct"],
                     "baskets": summary["Baskets"], "baskets_per_month": summary["Baskets"] * 30.4375 / span,
                     "switches": len(flips), "switch_trace": flips, "evaluations": selector["Evaluations"],
                     "missing_evidence": selector["Missing"], "terminal_mode": selector["Mode"],
                     "errors": summary["ErrorCount"], "open_positions": summary["OpenPositions"],
                     "forced_closes": summary["TerminalForcedCloses"], "receipt_sha256": sha(path)})
        if args.episode_protection:
            rows[-1]["episode_guard_rejections"] = selector["EpisodeGuardRejections"]
    transformed = args.neutral_xau_admission or args.yield_vintage_dir
    classification = ("ACTUAL_XAU_ADMISSION_DIAGNOSTIC" if transformed else
                      "ACTUAL_NATIVE_INCUMBENT_GUARD_DIAGNOSTIC" if args.episode_protection else
                      "ACTUAL_NATIVE_MEDIUM_COHORT_BIRTH_DIAGNOSTIC" if args.cohort_births else
                      "ACTUAL_SELECTOR_DWELL_DIAGNOSTIC" if args.dwell_days != 7 else
                      "ACTUAL_NATIVE_MEDIUM_HISTORICAL_PILOT")
    report = {"classification": classification, "continuous": args.continuous,
              "native_shadow_wallets": len(manifest["Arms"]),
              "shadow_workers": args.shadow_workers,
              "cohort_birth_policy": ("warm_start_anniversary_scale" if args.warm_start_recovery
                                      else "drought_gated_anniversary_scale" if args.cohort_drought_gate
                                      else "oldest_100_anniversary_500" if args.compact_cohorts else "coverage")
              if args.cohort_births else None,
              "selector_dwell_days": args.dwell_days,
              "xau_admission": "vintage_yield" if args.yield_vintage_dir else "neutral" if args.neutral_xau_admission else "archived",
              "replay_xau_sha256": sha(Path(manifest["Xau"])) if transformed else contract["input_sha256"]["xau.csv"],
              "xau_vintage_audit": read_json(args.output / "XAU_VINTAGE_INPUT_AUDIT.json") if args.yield_vintage_dir else None,
              "start": args.year, "input_cutoff": cutoff.isoformat(),
              "archived_cutoff": contract["cutoff_utc"],
              "archived_cutoff_matches": cutoff == instant(contract["cutoff_utc"]),
              "same_price_prefix_2023_2024": args.year in (2023, 2024),
              "price_sha256": {name: contract["input_sha256"][name] for name in PRICE_NAMES},
              "runtime_sha256": sha(runtime), "external_shadow_performance_file": False,
              "shadow_receipts_exact": exact, "evidence": evidence, "cost_arms": rows}
    (args.output / "MEDIUM_HISTORICAL_PILOT.json").write_text(json.dumps(report, indent=2) + "\n")
    if args.discard_staged_prices and not (args.continuous or args.shared_prices):
        for name in PRICE_NAMES:
            ((args.staging_directory or args.output) / name).unlink()
    print(json.dumps({key: [{k: v for k, v in r.items() if k != "switch_trace"} for r in rows]
                      if key == "cost_arms" else report[key] for key in ("start", "cost_arms")}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dotnet", "runtime", "canonical", "output"):
        parser.add_argument("--" + name, type=lambda path: Path(path).resolve(), required=True)
    parser.add_argument("--year", type=int, choices=range(2012, 2027), required=True)
    parser.add_argument("--continuous", action="store_true")
    parser.add_argument("--heap-mib", type=int, default=1536)
    parser.add_argument("--dwell-days", type=int, choices=(7, 21), default=7)
    parser.add_argument("--cohort-births", action="store_true")
    parser.add_argument("--compact-cohorts", action="store_true")
    parser.add_argument("--cohort-drought-gate", action="store_true")
    parser.add_argument("--warm-start-recovery", action="store_true")
    parser.add_argument("--episode-protection", action="store_true")
    parser.add_argument("--shadow-workers", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--shared-prices", type=lambda path: Path(path).resolve())
    parser.add_argument("--staging-directory", type=lambda path: Path(path).resolve())
    parser.add_argument("--review-existing", action="store_true")
    parser.add_argument("--discard-staged-prices", action="store_true")
    admission = parser.add_mutually_exclusive_group()
    admission.add_argument("--neutral-xau-admission", action="store_true")
    admission.add_argument("--yield-vintage-dir", type=lambda path: Path(path).resolve())
    parsed = parser.parse_args()
    if parsed.episode_protection and (parsed.cohort_births or parsed.dwell_days != 7
                                      or parsed.yield_vintage_dir or parsed.neutral_xau_admission):
        parser.error("Test the incumbent guard separately from the other historical diagnostics")
    if parsed.compact_cohorts and not parsed.cohort_births:
        parser.error("--compact-cohorts requires --cohort-births")
    if parsed.cohort_drought_gate and (not parsed.cohort_births or parsed.compact_cohorts):
        parser.error("--cohort-drought-gate requires full anniversary scales and --cohort-births")
    if parsed.warm_start_recovery and (not parsed.cohort_births or parsed.compact_cohorts or parsed.cohort_drought_gate):
        parser.error("--warm-start-recovery requires its own full anniversary cohort experiment")
    if parsed.staging_directory and (parsed.shared_prices or parsed.continuous or parsed.staging_directory == parsed.canonical):
        parser.error("Use a separate staging directory only for a rolling window that stages its own prices")
    if parsed.cohort_births and (parsed.dwell_days != 7 or parsed.yield_vintage_dir or parsed.neutral_xau_admission):
        parser.error("Test cohort births separately from the dwell and admission diagnostics")
    main(parsed)
