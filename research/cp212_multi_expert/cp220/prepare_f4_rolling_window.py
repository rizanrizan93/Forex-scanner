#!/usr/bin/env python3
"""Prepare a pinned priority rolling diagnostic from recovered canonical prices."""
import argparse
from datetime import date
import gzip
import json
from pathlib import Path
import shutil

from build_f4_cohort_book import MODES, require, sha
from prepare_f4_2023_plan import DLL, FLAGS, LOCKS, PROFILE

CUTOFF_2026 = "2026-10-09T20:59:00Z"


def archived_window(year, audit, continuous=False):
    if continuous:
        row = audit["continuous"]
        require(row["start"] == year, "continuous archive start mismatch")
        return (row["end"], row["adaptive"][0]["ActualCutoff"], row["reference"],
                {str(x["cost"]): x["EndingBalance"] for x in row["adaptive"]},
                row["book_sha256"], row["input_hashes"], 2011)
    if "rolling_new" in audit:
        row = next(row for row in audit["rolling_new"] if row["start"] == year)
        return (row["end"], row["adaptive"][0]["ActualCutoff"], row["reference"],
                {str(x["cost"]): x["EndingBalance"] for x in row["adaptive"]},
                row["book_sha256"], row["input_hashes"], year - 3)
    if "new" not in audit:
        # The early anchor report preserves controls and some donor outcomes.
        # Historical book hashes were unavailable. Require endpoint parity
        # against the archived control before qualifying any challenger.
        cuts = {2012: "2016-12-30T21:58:00Z", 2019: "2023-12-29T21:58:00Z"}
        require(year in cuts, "missing early anchor contract")
        row = next(x for x in audit["rows"] if x["start"] == year)
        locks = {"btc.csv": "14489ebc311c8a4279c2be105ad04c2fcaa332760c201347b447bc9f4f6de567"} if year == 2012 else {}
        return (row["end"], cuts[year], row["reference"]["reference"],
                {"1": row["normal"], "2": row["stress"]}, None, locks, max(2011, year - 3))
    row = audit["new"][str(year)]
    summary = next(x for x in audit.get("new_rows", audit.get("rows", [])) if x[0] == year)
    fields = dict(zip(audit["columns"], summary, strict=True))
    balance_keys = ("normal", "stress") if "normal" in fields else ("balance_normal", "balance_stress")
    balances = {str(i): fields[key] for i, key in enumerate(balance_keys, 1)}
    aliases = {"xau": "xau.csv", "eur": "eur.csv", "btc": "btc.csv", "daily": "market/market_daily.csv"}
    input_locks = {aliases.get(k, k): v for k, v in row.get("input_hashes", {}).items()}
    return (summary[1], row["cutoff"], row.get("standalone", row.get("reference")),
            balances, row["book_sha256"], input_locks, row["warmup"])


def stage_price(src, dst, warmup, end_year, cutoff):
    lower = str(warmup).encode()
    upper = str(end_year + 1).encode()
    intraday_cut = cutoff[:19].replace("T", " ").encode() if end_year == 2026 else None
    with src, dst.open("wb") as out:
        out.write(next(src))
        for row in src:
            if row[:4] >= upper or (intraday_cut and row[:19] > intraday_cut):
                break
            if row[:len(lower)] >= lower:
                out.write(row)


def prepare(args):
    year = args.year
    audit = json.loads(args.audit.read_text())
    end, cutoff, donors, f3_end, f3_book, input_locks, warmup = archived_window(year, audit, args.continuous)
    root = args.out.resolve()
    canonical = args.recovered.resolve()
    profile_file = args.profile.resolve()
    require(sha(profile_file) == PROFILE, "original CP136A profile hash")
    root.mkdir(parents=True, exist_ok=False)
    for path in ("market", "seed", "profiles"):
        (root / path).mkdir()

    for symbol in ("xau", "eur", "btc"):
        name = f"{symbol}.csv"
        path = canonical / "canonical" / name
        stream = gzip.open(canonical / "btc.csv.gz", "rb") if symbol == "btc" else path.open("rb")
        if symbol == "btc" and input_locks.get(name) == "14489ebc311c8a4279c2be105ad04c2fcaa332760c201347b447bc9f4f6de567":
            # This is the archived January 2019 physical feed. Native admission
            # must see no completed BTC mark inside an earlier replay window.
            from itertools import islice
            with stream, (root / name).open("wb") as dst:
                dst.writelines(islice(stream, 44641))
        else:
            stage_price(stream, root / name, warmup, end, cutoff)
    max_ticks = (date(end + 1, 1, 1).toordinal() - 1) * 864000000000
    daily = "market/market_daily.csv"
    with (canonical / "pilot" / daily).open("rb") as src, (root / daily).open("wb") as dst:
        dst.writelines(row for row in src if int(row.split(b",", 1)[0]) < max_ticks)
    for rel in LOCKS:
        if rel.startswith("seed/"):
            shutil.copyfile(canonical / "pilot" / rel, root / rel)
    (root / "macro_off.json").write_bytes(b"[]\n")
    for rel, expected in {**input_locks, **{k: h for k, h in LOCKS.items() if k.startswith("seed/")}}.items():
        require(sha(root / rel) == expected, f"archived rolling input mismatch: {rel}")
    profile0 = json.loads(profile_file.read_text())[0]
    profiles, ids = {}, {}
    for mode in MODES:
        pid = f"F4C_{year}_{mode}"
        profile = dict(profile0, Id=pid, Year=year, EndYear=end)
        if mode == "X":
            profile.update(Seed=None, EarlyMask=2, EarlyThreshold=1e100)
        elif mode == "M":
            profile.update(Seed=None, EarlyMask=5, EarlyThreshold=1000)
        rel = f"profiles/{pid}.json"
        (root / rel).write_text(json.dumps([profile], indent=2) + "\n")
        profiles[mode] = {"file": rel, "env": {"RESEARCH_CAAE_SHADOW": "dir:market"} if mode == "I" else {}}
        ids[mode] = pid
    primary = f"Y{year}_C100"
    common = {
        "birth_utc": f"{year}-01-01T00:00:00Z", "end_year": end, "cutoff_utc": cutoff,
        "inputs": {"xau": "xau.csv", "eur": "eur.csv", "btc": "btc.csv",
                   "macro": "macro_off.json", "seed_dir": "seed"},
        "common_env": FLAGS, "profiles": profiles, "profile_ids": ids,
    }
    arms = []
    for capital in args.capitals:
        arm = dict(common, id=f"Y{year}_C{capital}", capital=capital)
        if capital == 100:
            arm["expected_reference_balances"] = {mode: {"1": values[0], "2": values[1]}
                                                  for mode, values in donors.items()}
        arms.append(arm)
    locks = {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob("*")) if p.is_file()}
    plan = {
        "schema": "CP220F4C_PLAN_V1", "provenance": "ACTUAL_NATIVE_REPLAY",
        "scope": f"historical rolling start {year}; diagnostic dates only",
        "runtime_dll_sha256": DLL, "locked_files": locks, "primary_id": primary,
        "original_book_sha256": f3_book,
        "expected_f3_balance": f3_end, "cohorts": arms,
    }
    path = root / "plan.json"
    path.write_text(json.dumps(plan, indent=2) + "\n")
    print(year, path, sha(path), len(input_locks), "archived raw-input SHA matches", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("audit", "out", "recovered", "profile"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--year", type=int, choices=range(2012, 2027), required=True)
    parser.add_argument("--continuous", action="store_true")
    parser.add_argument("--capitals", type=int, nargs="+", default=[100])
    args = parser.parse_args()
    require(100 in args.capitals and len(set(args.capitals)) == len(args.capitals)
            and all(x > 0 for x in args.capitals), "unique positive capitals and one protected $100 arm required")
    prepare(args)
