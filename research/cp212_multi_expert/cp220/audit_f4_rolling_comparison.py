#!/usr/bin/env python3
"""Compare complete frozen F3 balances and verified native rolling arms."""

import argparse
import csv
from hashlib import sha256
import gzip
import json
from pathlib import Path
from statistics import geometric_mean, median

from build_f4_cohort_book import require, sha, timestamp
from promotion_gate import gate
from summarize_f4_pilot import compare, divergence, receipt_at, wallet_context


def load(path):
    return json.loads(path.read_text())


def paired_ratio(earlier, later):
    return later / earlier if earlier > 0 else None


def adaptive_terminal(evidence, year, cost, family, selection="CROSS_WALLET_EXPANDED"):
    if year in (2023, 2024):
        scope, variant = "COMMON_PHYSICAL_PILOT", selection
        root = evidence / family / str(year)
    elif year == 2025 and family == "ablation" and selection == "CROSS_WALLET_EXPANDED":
        scope, variant = "COHORT_TRANSFER_PILOT", "CROSS_WALLET_TRANSFER"
        root = evidence / "priority" / str(year) / "control"
    elif year == 2025 and family == "ablation" and selection == "AB_EXPANDED":
        scope, variant = "COHORT_TRANSFER_PILOT", selection
        root = evidence / family / str(year)
    else:
        return None, None
    directory = root / variant / str(cost)
    if not (directory / "accepted.json").is_file():
        return None, None
    record, receipt = receipt_at(directory)
    identity, summary = record["identity"], receipt["Summary"]
    require(identity["start"] == year and identity["cost"] == cost and identity["variant"] == variant
            and summary["cfg"]["Cost"] == cost and summary["TotalContributions"] == 100
            and not receipt["CashFlows"] and summary["EndingBalance"] == record["balance"],
            "adaptive terminal identity changed")
    return scope, record["balance"]


def selector_summary(receipt):
    selector = receipt["CP220F"]
    switches = selector["Switches"]
    marks = [timestamp(evidence["Known"]) < timestamp(switch["At"]).replace(
        hour=0, minute=0, second=0, microsecond=0)
        for switch in switches for evidence in switch["Evidence"]]
    require(all(marks), "selector used a non-prior evidence date")
    return {"evaluations": selector["Evaluations"], "missing": selector["Missing"],
            "switches": len(switches), "cross_wallet_switches": selector.get("CrossWalletSwitches", 0),
            "prior_switch_evidence_dates_verified": len(marks)}


def overlap_audit(evidence, plan_path, variant, cost, family="ablation"):
    dirs = [evidence / family / str(year) / variant / str(cost) for year in (2023, 2024)]
    if any(not (d / "accepted.json").is_file() for d in dirs):
        return None
    (old_record, old), (fresh_record, fresh) = (receipt_at(d) for d in dirs)
    plan, plan_digest = load(plan_path), sha(plan_path)
    old_spec, fresh_spec = (next(c for c in plan["cohorts"] if c["id"] == f"Y{year}_C100")
                            for year in (2023, 2024))
    require(old_spec["inputs"] == fresh_spec["inputs"] and old_spec["common_env"] == fresh_spec["common_env"],
            "price or configuration contract changed")
    require(old_spec["profiles"]["I"]["env"] == fresh_spec["profiles"]["I"]["env"], "profile flags changed")
    profiles = [load(plan_path.parent / spec["profiles"]["I"]["file"])[0] for spec in (old_spec, fresh_spec)]
    behavior = [{k: v for k, v in p.items() if k not in {"Id", "Year"}} for p in profiles]
    require(behavior[0] == behavior[1], "native strategy profile changed across starts")
    cutoff = timestamp(old_spec["cutoff_utc"])
    identities = [record["identity"] for record in (old_record, fresh_record)]
    require(identities[0]["manifest_sha256"] == identities[1]["manifest_sha256"]
            and identities[0]["runtime_dll_sha256"] == identities[1]["runtime_dll_sha256"],
            "cohort manifest or runtime changed")
    for year, ident, receipt in zip((2023, 2024), identities, (old, fresh), strict=True):
        s = receipt["Summary"]
        require(ident["start"] == year and ident["variant"] == variant and ident["cost"] == cost
                and ident["plan_sha256"] == plan_digest and s["cfg"]["Cost"] == cost
                and timestamp(s["ActualCutoff"]) == cutoff and s["TotalContributions"] == 100
                and not receipt["CashFlows"], "historical run contract changed")
    overlap_at = timestamp(fresh_spec["birth_utc"])
    matched_age_at = timestamp(old_spec["birth_utc"]) + (cutoff - overlap_at)
    old_balance, fresh_balance = (r["Summary"]["EndingBalance"] for r in (old, fresh))
    return {"family": family, "variant": variant, "cost": cost, "common_cutoff_utc": cutoff.isoformat(),
            "common_calendar_start_utc": overlap_at.isoformat(), "input_plan_sha256": plan_digest,
            "runtime_dll_sha256": identities[0]["runtime_dll_sha256"],
            "primary_book_sha256": [i["book_sha256"] for i in identities],
            "cohort_book_sha256": [i["cohort_sha256"] for i in identities],
            "receipt_sha256": [r["receipt_sha256"] for r in (old_record, fresh_record)],
            "ending_usd": {"2023": old_balance, "2024": fresh_balance},
            "later_over_earlier": paired_ratio(old_balance, fresh_balance),
            "prior_wallet_at_common_start": [wallet_context(r, overlap_at) for r in (old, fresh)],
            "start_2023_matched_age_utc": matched_age_at.isoformat(),
            "start_2023_prior_wallet_at_matched_age": wallet_context(old, matched_age_at),
            "selector": {"2023": selector_summary(old), "2024": selector_summary(fresh)},
            "first_overlap_divergence": compare(old, fresh, start_at=overlap_at)}


def same_start_ablation(evidence, year, cost, base_name, candidate_family):
    candidate_name = "CROSS_WALLET_EXPANDED"
    dirs = [evidence / "ablation" / str(year) / base_name / str(cost),
            evidence / candidate_family / str(year) / candidate_name / str(cost)]
    if any(not (d / "accepted.json").is_file() for d in dirs):
        return None
    (base, old), (candidate, new) = (receipt_at(d) for d in dirs)
    locks = ("plan_sha256", "manifest_sha256", "book_sha256", "cohort_sha256", "start", "cost")
    require(all(base["identity"][key] == candidate["identity"][key] for key in locks),
            "incomparable same-start ablation")
    common, old_switch, new_switch = divergence(old["CP220F"]["Switches"], new["CP220F"]["Switches"],
                                                 ("At", "From", "To"))
    decision_fields = ("At", "From", "To", "Cohort", "CrossWalletPair", "Evidence")
    decisions = [[{key: switch.get(key) for key in decision_fields} for switch in r["CP220F"]["Switches"]]
                 for r in (old, new)]
    same_evidence, old_decision, new_decision = divergence(*decisions, decision_fields)
    scale_checked = []
    if candidate_family == "f4u":
        for switch in new["CP220F"]["Switches"]:
            if not switch.get("CrossWalletPair"):
                continue
            pair = switch["Evidence"]
            require(len(pair) == 2, "cross-wallet switch lacks a paired score")
            ratios = {cost_key: paired_ratio(min(p[cost_key] for p in pair), max(p[cost_key] for p in pair))
                      for cost_key in ("StartN", "StartS")}
            require(all(value is not None and value <= 2 for value in ratios.values()),
                    "F4U executed a distant donor pair")
            scale_checked.append({"at_utc": switch["At"], "pair": switch["CrossWalletPair"],
                                  "larger_to_smaller": ratios})
    return {"year": year, "cost": cost, "variants": [base_name, candidate_name],
            "candidate_family": candidate_family,
            "receipt_sha256": [base["receipt_sha256"], candidate["receipt_sha256"]],
            "ending_usd": [base["balance"], candidate["balance"]],
            "floating_dd_pct": [base["dd"], candidate["dd"]],
            "margin_pct": [base["margin"], candidate["margin"]],
            "candidate_over_base": paired_ratio(base["balance"], candidate["balance"]),
            "initial_identical_switches": common, "first_different_switch": [old_switch, new_switch],
            "initial_identical_switches_and_evidence": same_evidence,
            "first_different_switch_or_evidence": [old_decision, new_decision],
            "executed_f4u_scale_checks": scale_checked, "first_financial_divergence": compare(old, new)}


def gate_receipt(directory, engine):
    record, raw = receipt_at(directory)
    ident, summary = record["identity"], raw["Summary"]
    ancestry = {key: ident[key] for key in ("plan_sha256", "manifest_sha256", "book_sha256", "cohort_sha256")}
    return {"engine": engine, "scope": "ROLLING", "start": ident["start"], "cost": ident["cost"],
            "input_manifest_sha256": sha256(json.dumps(ancestry, sort_keys=True).encode()).hexdigest(),
            "cutoff": summary["ActualCutoff"], "initial": summary["TotalContributions"],
            "leverage": summary["cfg"]["Leverage"], "cost_model_id": "NATIVE_PAIRED_COST",
            "replay_protocol_id": "CP220_ADAPTIVE_PATH_B", "receipt_verified": True,
            "additional_cash": len(raw["CashFlows"]), "errors": summary["ErrorCount"],
            "terminal_forced_closes": summary["TerminalForcedCloses"], "open_positions": summary["OpenPositions"],
            "balance": summary["EndingBalance"], "dd": summary["MaxEquityDDPct"],
            "margin": summary["MaxObservedMarginPct"]}


def promotion_checks(evidence):
    reference = []
    for year in (2023, 2024):
        for cost in (1, 2):
            directory = evidence / "ablation" / str(year) / "AB_EXPANDED" / str(cost)
            if (directory / "accepted.json").is_file():
                reference.append(gate_receipt(directory, "F4A_B"))
    checks = {}
    for family, name in (("ablation", "F4E"), ("f4u", "F4U")):
        candidate = []
        for year in (2023, 2024):
            for cost in (1, 2):
                directory = evidence / family / str(year) / "CROSS_WALLET_EXPANDED" / str(cost)
                if (directory / "accepted.json").is_file():
                    candidate.append(gate_receipt(directory, name))
        checks[name] = {"reference": "F4A_B", "pilot_balance_summary": balance_summary(candidate),
                        "reference_balance_summary": balance_summary(reference),
                        "matched_pilot_check": gate(reference, candidate, require_full=False),
                        "full_matrix_check": gate(reference, candidate)}
    return checks


def balance_summary(rows):
    balances = [r["balance"] for r in rows]
    return {"arms": len(rows), "floor_usd": min(balances, default=None), "best_usd": max(balances, default=None),
            "median_usd": median(balances) if balances else None,
            "geometric_mean_usd": geometric_mean(balances) if balances and min(balances) > 0 else None,
            "risk_pass_arms": sum(r["dd"] < 60 and r["margin"] <= 50 for r in rows),
            "max_floating_dd_pct": max((r["dd"] for r in rows), default=None)}


def full_window_summary(rows):
    paired = {(r["start"], r["cost"]): r for r in rows}
    years = [year for year in range(2012, 2022) if all((year, cost) in paired for cost in (1, 2))]
    floors = [min(paired[year, cost]["balance"] for cost in (1, 2)) for year in years]
    return {"both_cost_windows": len(years), "worst_both_cost_floor_usd": min(floors, default=None),
            "median_both_cost_floor_usd": median(floors) if floors else None,
            "both_costs_million_usd": sum(floor >= 1_000_000 for floor in floors),
            "both_costs_risk_pass": sum(all(paired[year, cost]["dd"] < 60 and paired[year, cost]["margin"] <= 50
                                            for cost in (1, 2)) for year in years),
            "normal": balance_summary([r for r in rows if r["cost"] == 1]),
            "stress_2x": balance_summary([r for r in rows if r["cost"] == 2])}


def f4s_overlap(native_root, pairs):
    results = []
    common_start = timestamp("2024-01-01T00:00:00Z")
    for cost in (1, 2):
        if any((year, cost) not in pairs for year in (2023, 2024)):
            continue
        records = [pairs[year, cost] for year in (2023, 2024)]
        receipts = []
        for record in records:
            paths = list(native_root.glob(f'{cost}*/F4S_R{record["start"]}_B_cost{cost}.json.gz'))
            matches = [path for path in paths if sha(path) == record["receipt_sha256"]]
            require(len(matches) == 1, "F4S overlap receipt identity")
            with gzip.open(matches[0], "rt") as stream:
                receipts.append(json.load(stream))
        old, fresh = receipts
        require(old["Summary"]["ActualCutoff"] == fresh["Summary"]["ActualCutoff"], "F4S overlap cutoff changed")
        comparison = compare(old, fresh, start_at=common_start)
        wallets = [wallet_context(receipt, common_start) for receipt in receipts]
        for row in (*wallets, *comparison["prior_wallet_at_first_intent_mismatch"]):
            if row is not None:
                del row["active_mode_from_switch_log"], row["last_switch_at"]
        results.append({"cost": cost, "ending_balances_usd": [r["balance"] for r in records],
                        "receipt_sha256": [r["receipt_sha256"] for r in records],
                        "prior_wallet_at_common_start": wallets, "first_overlap_divergence": comparison})
    return results


def main(args):
    baseline = load(args.baseline)
    f3 = {r["start"]: r for r in baseline["rows"]}
    report = load(args.f4s)
    f4s = {(r["start"], r["cost"]): r for r in report["rows"] if r["window_kind"] != "CONTINUOUS"}
    args.out.mkdir(parents=True, exist_ok=True)
    overlap_specs = (("ablation", "AB_EXPANDED"), ("ablation", "CROSS_WALLET_EXPANDED"),
                     ("f4u", "CROSS_WALLET_EXPANDED"))
    overlaps = [row for family, variant in overlap_specs for cost in (1, 2)
                if (row := overlap_audit(args.evidence, args.plan, variant, cost, family)) is not None]
    test_specs = (("AB_EXPANDED", "ablation"), ("AB_EXPANDED", "f4u"), ("CROSS_WALLET_EXPANDED", "f4u"))
    ablations = [row for year in (2023, 2024) for cost in (1, 2)
                 for base, family in test_specs
                 if (row := same_start_ablation(args.evidence, year, cost, base, family)) is not None]
    with (args.out / "ROLLING_BALANCE_COMPARISON_2012_2026.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("start", "end", "window_kind", "f3_normal_usd", "f3_stress_2x_usd",
                         "f4s_normal_usd", "f4s_stress_2x_usd", "f4ab_normal_usd", "f4ab_stress_2x_usd",
                         "f4ab_evidence_scope", "f4e_normal_usd", "f4e_stress_2x_usd",
                         "f4e_evidence_scope", "f4u_normal_usd", "f4u_stress_2x_usd"))
        for year in range(2012, 2027):
            previous = f3[year]
            (scope_n, normal), (scope_s, stress) = (adaptive_terminal(args.evidence, year, cost, "ablation")
                                                  for cost in (1, 2))
            _, f4u_normal = adaptive_terminal(args.evidence, year, 1, "f4u")
            _, f4u_stress = adaptive_terminal(args.evidence, year, 2, "f4u")
            (ab_scope_n, ab_normal), (ab_scope_s, ab_stress) = (
                adaptive_terminal(args.evidence, year, cost, "ablation", "AB_EXPANDED") for cost in (1, 2))
            writer.writerow((year, previous["end"], "FIVE_YEAR" if year <= 2021 else "PARTIAL",
                             previous["normal"], previous["stress"],
                             *(f4s.get((year, c), {}).get("balance") for c in (1, 2)),
                             ab_normal, ab_stress, ab_scope_n or ab_scope_s, normal, stress,
                             scope_n or scope_s, f4u_normal, f4u_stress))

    adjacent_f4s = []
    for year in range(2012, 2026):
        for cost in (1, 2):
            earlier, later = f4s.get((year, cost)), f4s.get((year + 1, cost))
            if earlier is not None and later is not None:
                adjacent_f4s.append({"starts": [year, year + 1], "cost": cost,
                                     "shared_cutoff": earlier["actual_cutoff"] == later["actual_cutoff"],
                                     "earlier_usd": earlier["balance"], "later_usd": later["balance"],
                                     "later_over_earlier": paired_ratio(earlier["balance"], later["balance"])})
    output = {"scope": "Independent USD 100 launches. An ending-balance inversion is a diagnostic, not proof of a replay defect.",
              "f3_2024_over_2023": {str(cost): paired_ratio(f3[2023][key], f3[2024][key])
                                   for cost, key in ((1, "normal"), (2, "stress"))},
              "same_physical_plan_native_2023_2024": overlaps, "f4s_adjacent_starts": adjacent_f4s,
              "f4s_2023_2024_filled_order_audit": f4s_overlap(args.f4s_native_root, f4s) if args.f4s_native_root else [],
              "isolated_cross_wallet_ablation": ablations,
              "promotion_checks": promotion_checks(args.evidence),
              "f4s_matrix_completed_arms": report["completed_arms"]}
    f3_full = [{"start": r["start"], "cost": cost, "balance": r[key], "dd": r["dd_" + key],
                "margin": r["margin_" + key]} for r in f3.values() if r["start"] <= 2021
               for cost, key in ((1, "normal"), (2, "stress"))]
    output["engine_comparison"] = {
        "five_year": {"F3": full_window_summary(f3_full),
                      "F4S": full_window_summary([r for r in report["rows"] if r["window_kind"] == "FIVE_YEAR"])},
        "continuous": {"F3": [{"cost": r["cost"], "balance": r["EndingBalance"], "dd": r["MaxEquityDDPct"],
                               "margin": r["MaxObservedMarginPct"]} for r in baseline["continuous"]["adaptive"]],
                       "F4S": [{key: r[key] for key in ("cost", "balance", "dd", "margin")}
                               for r in report["rows"] if r["window_kind"] == "CONTINUOUS"]},
        "scope": "F3 and F4S use their archived replay protocols. Full five-year metrics exclude starts 2022–2026."
    }
    (args.out / "ADJACENT_START_AUDIT_2023_2024.json").write_text(json.dumps(output, indent=2) + "\n")
    print(f"{len(overlaps)}/6 adaptive overlap pairs, {len(adjacent_f4s)} F4S adjacent-start observations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "f4s", "evidence", "plan", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--f4s-native-root", type=Path)
    main(parser.parse_args())
