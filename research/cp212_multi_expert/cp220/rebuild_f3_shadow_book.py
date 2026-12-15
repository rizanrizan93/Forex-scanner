#!/usr/bin/env python3
"""Rebuild the pre-F4 common-mark shadow book from exact-cost native receipts."""
import argparse
import bisect
import csv
import datetime as dt
import gzip
import json
import math
from pathlib import Path

from build_f4_cohort_book import MODES, require, sha, timestamp

ORIGINAL_2023 = "33be9c3269744468e12d6e73ae285f5b5a740246c97144c368e2ae14732e0787"
DAY = dt.timedelta(days=1)
HOUR = dt.timedelta(hours=1)


def original_daily(receipt, year, end_year):
    cash = sorted([(timestamp(t["At"]), t["Balance"]) for t in receipt["CashLedger"]],
                  key=lambda p: p[0])
    equity = sorted([(timestamp(t["At"]), t["Equity"]) for t in receipt["EquityCurve"]],
                    key=lambda p: p[0])
    events = [(timestamp(t["EntryTime"]), 1) for t in receipt["OrderLedger"]]
    events += [(timestamp(t["ClosingTime"]), -1) for t in receipt["OrderLedger"]]
    events.sort(key=lambda item: item[0])
    cash_times = [t for t, _ in cash]
    equity_times = [t for t, _ in equity]
    event_times = [t for t, _ in events]
    open_counts = [0]
    for _, change in events:
        open_counts.append(open_counts[-1] + change)

    marks = {}
    at = dt.datetime(year, 1, 2, tzinfo=dt.timezone.utc)
    end = min(dt.datetime(end_year + 1, 1, 1, tzinfo=dt.timezone.utc),
              timestamp(receipt["Summary"]["ActualCutoff"]))
    while at <= end:
        cash_index = bisect.bisect_left(cash_times, at) - 1
        event_index = bisect.bisect_left(event_times, at)
        equity_index = bisect.bisect_left(equity_times, at) - 1
        if open_counts[event_index] == 0:
            value = cash[cash_index][1] if cash_index >= 0 else 100.
        elif (equity_index >= 0 and equity_times[equity_index] >= at - HOUR
              and (cash_index < 0 or cash_times[cash_index] <= equity_times[equity_index])
              and (event_index == 0 or event_times[event_index - 1] <= equity_times[equity_index])):
            value = equity[equity_index][1]
        else:
            at += DAY
            continue
        if math.isfinite(value) and value > 0:
            marks[at] = value
        at += DAY
    return marks


def rebuild(arms, year, end_year, path, expected=None):
    maps = {}
    for mode in MODES:
        for cost in (1, 2):
            receipt, receipt_sha = arms[mode, cost]
            require(sha(receipt) == receipt_sha, f"{mode} {cost}: receipt hash")
            with gzip.open(receipt, "rt") as stream:
                data = json.load(stream)
            require(data["Summary"]["TotalContributions"] == 100 and not data["CashFlows"],
                    "original shadow book requires native $100 arms")
            require(not data.get("CP220F", {}).get("Enabled", False), "adaptive shadow reference")
            maps[mode, cost] = original_daily(data, year, end_year)
    common = sorted(set.intersection(*(set(marks) for marks in maps.values())))
    require(common, "empty common marks")
    scratch = path.with_suffix(".pending")
    with scratch.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["at", "donor", "cohort", "normal", "stress"])
        for at in common:
            for mode in MODES:
                writer.writerow([at.isoformat(), mode, "FRESH", maps[mode, 1][at], maps[mode, 2][at]])
    actual = sha(scratch)
    print(f"{year} {len(common)} common days {actual}", flush=True)
    require(expected is None or actual == expected, "original book identity mismatch")
    scratch.replace(path)
    return len(common), actual


def from_accepted(evidence, year, path):
    arms = {}
    for mode in MODES:
        for cost in (1, 2):
            directory = evidence / f"Y{year}_C100" / mode / str(cost)
            record = json.loads((directory / "accepted.json").read_text())
            receipts = list(directory.glob("*.json.gz"))
            require(len(receipts) == 1, f"{mode} {cost}: expected one native receipt")
            arms[mode, cost] = receipts[0], record["receipt_sha256"]
    plan_file = evidence / "plan.json"
    plan = json.loads(plan_file.read_text()) if plan_file.exists() else {}
    spec = next((x for x in plan.get("cohorts", []) if x["id"] == f"Y{year}_C100"), {})
    expected = ORIGINAL_2023 if year == 2023 else plan.get("original_book_sha256")
    return rebuild(arms, year, spec.get("end_year", 2026), path, expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    from_accepted(args.evidence, args.year, args.out)
