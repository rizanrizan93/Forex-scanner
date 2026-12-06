"""Chronological paired-cost screen of cross-asset residual dislocations."""

import argparse
from collections import defaultdict
from itertools import product
import json
from pathlib import Path

import numpy as np
import pandas as pd

from run_replay import CANONICAL, digest
from screen_v9_xau_swing_alpha import CUT, MINUTE, SCENARIOS, metrics, price_shadow, run_policy


PREFIXES = tuple(pd.Timestamp(f"{year}-01-01",tz="UTC") for year in (2016,2023))
SPLIT = pd.Timestamp("2019-01-01",tz="UTC").value//MINUTE


def load_market(path, columns):
    if digest(path) != CANONICAL[path.name]:
        raise ValueError(f"Unverified canonical input: {path.name}")
    frame = pd.read_csv(path,usecols=["timestamp",*columns],parse_dates=["timestamp"],
                        date_format="ISO8601").set_index("timestamp")
    if not frame.index.is_monotonic_increasing or not frame.index.is_unique:
        raise ValueError(f"Invalid minute chronology: {path.name}")
    return frame


def complete_bars(frame, rule, columns):
    group = frame.resample(rule)
    bars = group.agg(columns)
    bars = bars[group["close"].count() >= .9*rule.total_seconds()/60]
    bars.index += rule
    return bars


def aligned(xau, eur, horizon):
    rule = pd.Timedelta(minutes=horizon)
    x = complete_bars(xau,rule,{"open":"first","high":"max","low":"min","close":"last"})
    e = complete_bars(eur,rule,{"close":"last"}).rename(columns={"close":"euro"})
    data = x.join(e,how="inner")
    adjacent = data.index.to_series().diff()==rule
    returns = np.log(data[["close","euro"]]).diff().where(adjacent,axis=0)
    previous = data["close"].shift().fillna(data["open"])
    tr = pd.concat([data["high"]-data["low"],(data["high"]-previous).abs(),
                    (data["low"]-previous).abs()],axis=1).max(axis=1)
    return returns,data,tr.ewm(alpha=1/14,adjust=False).mean()


def exposures(returns, window):
    gold,euro = returns["close"],returns["euro"]
    gx = gold.shift(1).rolling(window,min_periods=int(window*.8))
    ex = euro.shift(1).rolling(window,min_periods=int(window*.8))
    euro_var = ex.var()
    beta = gx.cov(euro.shift(1))/euro_var.where(euro_var>1e-12)
    centered = gold-gx.mean()-beta*(euro-ex.mean())
    scale = (gx.var()-beta.pow(2)*euro_var).clip(lower=0)**.5
    z = centered/scale.where(scale>1e-6)
    return z.replace([np.inf,-np.inf],np.nan)


def opportunity_sets(xau, eur, cutoff):
    times = xau.index.asi8//MINUTE
    rows = {}
    for horizon in (30,60):
        returns,bars,atr = aligned(xau,eur,horizon)
        clock = bars.index.asi8//MINUTE
        lookup = np.searchsorted(times,clock)
        indices = np.minimum(lookup,len(times)-1)
        dates = xau.index[indices]
        allowed = ((lookup<len(times)) & ((times[indices]-clock)<=1) & (dates<cutoff) &
                   (dates.dayofweek<5) & ((dates.dayofweek!=4) | (dates.hour<22)) & (atr.to_numpy()>0))
        for window in (96,192):
            z = exposures(returns,window)
            for threshold in (1.75,2.25):
                crossed = (z.abs()>=threshold) & (z.shift().abs()<threshold)
                keep = allowed & crossed.to_numpy()
                rows[horizon,window,threshold] = (indices[keep],atr.to_numpy()[keep],
                                                  np.sign(z.to_numpy()[keep]).astype(int))
    return rows


def simulate(frame, groups):
    times = frame.index.asi8//MINUTE
    arrays = (times,) + tuple(frame[column].to_numpy() for column in ("open","high","low","spread","roll"))
    specs = []
    events = defaultdict(list)
    for (horizon,window,threshold),(indices,atr,sign) in groups.items():
        for side,target,hold in product((-1,1),(1.25,2.),(3,6)):
            contract = len(specs)
            specs.append({"bar_minutes":horizon,"lookback":window,"threshold":threshold,
                          "direction":"fade" if side==-1 else "momentum", "target_r":target,
                          "hold_minutes":hold*horizon,"raw":len(indices)})
            for direction in (-1,1):
                keep = side*sign==direction
                e = indices[keep]
                paired = [price_shadow(*arrays,e,atr[keep],direction,1.4,target,horizon*hold,*cost)
                          for cost in SCENARIOS]
                for j,i in enumerate(e):
                    durations = tuple(int(v[0][j]) for v in paired)
                    returns = tuple(float(v[1][j]) for v in paired)
                    events[int(times[i])].append((contract,durations,returns))
    return specs,events


def main():
    parser = argparse.ArgumentParser()
    for arg in ("xau","eur","output"):
        parser.add_argument(f"--{arg}",type=Path,required=True)
    args = parser.parse_args()
    xau = load_market(args.xau,["open","high","low","close","spread","roll"])
    eur = load_market(args.eur,["close"])
    groups = opportunity_sets(xau,eur,CUT)
    specs,events = simulate(xau,groups)
    choices,fills = run_policy(events)
    checks = {}
    for cutoff in PREFIXES:
        xp,ep = xau[xau.index<cutoff],eur[eur.index<cutoff]
        truncated = opportunity_sets(xp,ep,cutoff)
        for key,(entries,atr,sign) in groups.items():
            prefix = entries<len(xp)
            for a,b in zip((entries[prefix],atr[prefix],sign[prefix]),truncated[key]):
                if not np.array_equal(a,b):
                    raise ValueError(f"Raw geometry prefix changed: {cutoff} {key}")
        _,earlier = simulate(xp,truncated)
        selected,_ = run_policy(earlier)
        if selected != [r for r in choices if r[0]<cutoff.value//MINUTE]:
            raise ValueError(f"Causal selection prefix changed: {cutoff}")
        checks[cutoff.isoformat()] = {"raw_group_opportunities":sum(len(x[0]) for x in truncated.values()),
                                     "selection_matches":len(selected)}
    windows = {"full":fills,"2012_to_2018":[[x for x in r if x[0]<SPLIT] for r in fills],
               "2019_to_2026":[[x for x in r if x[0]>=SPLIT] for r in fills]}
    results = {key:[metrics(group) for group in rows] for key,rows in windows.items()}
    wide = results["full"][-1]
    passes = (wide["n"]>=180 and wide["profit_factor"] is not None and wide["profit_factor"]>=1.10
              and all(x["log_growth_at_one_percent"]>0 for x in results["full"])
              and all(results[k][-1]["log_growth_at_one_percent"]>0 for k in ("2012_to_2018","2019_to_2026")))
    report = {"status":"NATIVE_TRIAL_ELIGIBLE" if passes else "CAUSAL_SHADOW_TERMINAL_NO_PROMOTION",
              "kind":"Non-overlapping XAU shadow screen using EURUSD as information",
              "input_sha256":{p.name:CANONICAL[p.name] for p in (args.xau,args.eur)},
              "source_sha256":digest(Path(__file__)), "exit_model_sha256":digest(Path(__file__).with_name("screen_v9_xau_swing_alpha.py")),
              "contracts":specs,"unique_decision_minutes":len(events),"contract_opportunities":sum(len(v) for v in events.values()),
              "paired_costs":SCENARIOS,"prefix_validation":checks,"selected_decisions":len(choices),"windows":results}
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:report[k] for k in ("status","contract_opportunities","prefix_validation","selected_decisions","windows")}),flush=True)


if __name__ == "__main__":
    main()
