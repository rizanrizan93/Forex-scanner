"""Attribute admission differences on CP66's retained, independently scored XAU opportunities."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from run_replay import CANONICAL, FROZEN_XAU_TAPE, digest
from screen_v9_xau_incumbent import MINUTE, SCENARIOS, label, load, measures


def main():
    parser = argparse.ArgumentParser()
    for name in ("xau", "tape", "context", "output"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    args = parser.parse_args()
    manifest = json.loads(args.context.with_suffix(".manifest.json").read_text())
    if (digest(args.xau) != CANONICAL[args.xau.name] or digest(args.tape) != FROZEN_XAU_TAPE
            or manifest["output_sha256"] != digest(args.context) or manifest["decision_sha256"] != FROZEN_XAU_TAPE):
        raise ValueError("Mismatched canonical market, raw tape or vintage context")

    xau = load(args.xau,["spread","roll","buy_ok","sell_ok"])
    signals = sorted(json.loads(args.tape.read_text())["Signals"],key=lambda row:pd.Timestamp(row["At"]))
    times = pd.DatetimeIndex([row["At"] for row in signals])
    actual = xau.index.get_indexer(times)
    matched = actual >= 0
    times, indices = times[matched], actual[matched]
    minute = times.asi8//MINUTE
    matched_signals = [row for row,keep in zip(signals,matched) if keep]
    side, atr, anchor = (np.array([row[key] for row in matched_signals]) for key in ("Side","Atr","Anchor"))
    context = pd.read_csv(args.context,parse_dates=["decision_utc"],date_format="ISO8601")
    context = context.set_index("decision_utc").loc[times]
    archived = np.where(side>0,xau["buy_ok"].to_numpy()[indices],xau["sell_ok"].to_numpy()[indices])==1
    vintage = np.where(side>0,context["yield_buy_allowed"],context["yield_sell_allowed"])
    inputs = (xau.index.asi8//MINUTE,*(xau[name].to_numpy() for name in ("open","high","low","spread","roll")))
    outcomes = [label(*inputs,indices,side,atr,anchor,*cost) for cost in SCENARIOS]

    cohorts = {"archived_allowed":archived, "vintage_allowed":vintage,
               "both":archived & vintage, "only_archived":archived & ~vintage,
               "only_vintage":~archived & vintage, "neither":~archived & ~vintage}
    data = {}
    for name, selected in cohorts.items():
        rows = [[(t,end,value) for t,end,value,keep in zip(minute,ends,returns,selected) if keep and end>=0]
                for ends,returns in outcomes]
        data[name] = measures(rows)
    result = {"scope":"Matched raw XAU candidate cohorts, independently scored initial-risk units. No shared wallet.",
              "scenarios":SCENARIOS,"context_sha256":digest(args.context),"matching_market_timestamps":len(minute),
              "cohorts":data}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
