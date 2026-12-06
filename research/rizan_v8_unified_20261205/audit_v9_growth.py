"""Verify V9 native terminal receipts and attribute differences at matched events."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path

from audit_edge_recovery import LATE, START, aggregate, digest, events, load_native, match, read, summarize
from run_replay import CANONICAL


HERE = Path(__file__).resolve().parent
BASE = "rank-xau-downside-guard"
CORE = ("v9-cp17b-donor", "v9-cp17b-native", "v9-10512-causal")
NATIVE_XAU = ("v9-xau-off-control", "v9-xau-qualified")
FROZEN_XAU_TAPE = "be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e"


def archive_flag_audit(canonical, tape):
    """Archived flags have no certified vintages; read them only for attribution."""
    if digest(canonical) != CANONICAL[canonical.name] or digest(tape) != FROZEN_XAU_TAPE:
        raise ValueError("Unexpected hashed archive input")
    sources = {signal["At"].replace("T", " ").replace("Z", "+00:00"): signal["Side"]
               for signal in read(tape)["Signals"]}
    windows = defaultdict(lambda: defaultdict(int))
    with canonical.open() as stream:
        for row in csv.reader(stream):
            stamp = row[0]
            side = sources.pop(stamp, None)
            if side is not None:
                result = "direction_flag_pass" if row[7 if side > 0 else 8] == "1" else "direction_flag_reject"
                windows[stamp[:4]][result] += 1
    for stamp in sources:
        windows[stamp[:4]]["source_without_exact_m1"] += 1
    return {"use": "Historical attribution only, excluded from V9 admission",
            "canonical_sha256": CANONICAL[canonical.name], "source_tape_sha256": FROZEN_XAU_TAPE,
            "by_year": dict(sorted(windows.items()))}


def decompose(data, start):
    buckets = defaultdict(list)
    for key, v in events(data, start).items():
        symbol, _, family, _ = key
        sleeve = "source15" if family.startswith("SOURCE15/") else "native"
        buckets[f"{symbol}/{sleeve}"].append(v)
    return {key: aggregate(values) for key, values in sorted(buckets.items())}


def compare(left, right, start):
    result = match(left, right, start)
    result["matched_size_and_geometry_delta_usd"] = (
        result["common_in_challenger"]["pnl_usd"] - result["common_in_control"]["pnl_usd"])
    result["changed_event_net_delta_usd"] = result["challenger_only"]["pnl_usd"] - result["control_only"]["pnl_usd"]
    return result


def main(args):
    arms = (*CORE, *NATIVE_XAU) if args.include_cp58 else CORE
    output = {"status": "NATIVE_MATCHED_LEDGER_DIAGNOSTIC", "control": BASE,
              "scope": "Economic fill keys are symbol, side, module/family and signal timestamp. "
                       "Bankroll compounding and execution geometry both affect common fill dollars. "
                       "Overlapping intervals indicate possible opportunity displacement.",
              "historical_xau_flags": archive_flag_audit(args.canonical_xau, args.base_xau_tape),
              "costs": {}}
    for cost in (1, 2):
        loaded = {arm: load_native(args.runs, HERE, arm, cost) for arm in (BASE, *arms)}
        baseline = loaded[BASE][0]
        c = output["costs"][str(cost)] = {}
        for arm, (data, receipt) in loaded.items():
            row = summarize(data, receipt)
            row["sleeves"] = decompose(data, START)
            row["late_sleeves"] = decompose(data, LATE)
            pnl = math.fsum(value["pnl_usd"] for value in row["sleeves"].values())
            if abs(pnl - (row["ending_balance"] - 100)) > .001:
                raise ValueError(f"Unreconciled sleeve attribution {arm} cost {cost}")
            if arm != BASE:
                comparator = loaded["v9-cp17b-donor"][0] if arm == "v9-cp17b-native" else baseline
                row["matched_control"] = "v9-cp17b-donor" if arm == "v9-cp17b-native" else BASE
                row["matched"] = {"full": compare(comparator, data, START),
                                  "post_2018": compare(comparator, data, LATE)}
            c[arm] = row
    args.out.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--canonical-xau", type=Path, required=True)
    parser.add_argument("--base-xau-tape", type=Path, required=True)
    parser.add_argument("--include-cp58", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    main(parser.parse_args())
