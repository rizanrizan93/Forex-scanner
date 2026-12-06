"""Screen confirmed XAU range reclaims on completed historical bars."""

import argparse
from collections import defaultdict
from itertools import product
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from run_replay import CANONICAL, digest
from screen_v9_xau_eur_residual import PREFIXES, SPLIT, complete_bars, load_market
from screen_v9_xau_swing_alpha import CUT, MINUTE, SCENARIOS, metrics, price_shadow, run_policy


def signals(frame, cutoff):
    times = frame.index.asi8 // MINUTE
    all_signals = {}
    for horizon in (30,60):
        rule = pd.Timedelta(minutes=horizon)
        bars = complete_bars(frame,rule,{"open":"first","high":"max","low":"min","close":"last"}).asfreq(rule)
        clock = bars.index.asi8 // MINUTE
        ix = np.searchsorted(times,clock)
        indices = np.minimum(ix,len(times)-1)
        dates = frame.index[indices]
        previous = bars["close"].ffill().shift(1)
        volatility = pd.concat([bars["high"]-bars["low"],(bars["high"]-previous).abs(),
                              (bars["low"]-previous).abs()],axis=1).max(axis=1)
        atr = volatility.ewm(alpha=1/14,adjust=False,min_periods=24).mean().shift(1)
        traveled = bars["close"].shift(1).diff().abs().rolling(24,min_periods=22).sum()
        displacement = (bars["close"].shift(1)-bars["close"].shift(25)).abs()
        efficiency = displacement/traveled.where(traveled>0)
        shared = ((ix<len(times)) & (times[indices]-clock<=1) & (dates<cutoff) &
                  (dates.dayofweek<5) & ((dates.dayofweek!=4)|(dates.hour<22)) &
                  (efficiency<=.35).to_numpy() & (atr.to_numpy()>0))
        span = bars["high"]-bars["low"]
        close_location = (bars["close"]-bars["low"])/span.where(span>0)
        for lookback in (12,24):
            minimum = math.ceil(.9*lookback)
            low = bars["low"].shift(1).rolling(lookback,min_periods=minimum).min()
            high = bars["high"].shift(1).rolling(lookback,min_periods=minimum).max()
            sweeps_low = bars["low"]<low-.10*atr
            sweeps_high = bars["high"]>high+.10*atr
            up = sweeps_low & ~sweeps_high & (bars["close"]>=low+.15*atr) & (bars["close"]<=high)
            down = sweeps_high & ~sweeps_low & (bars["close"]<=high-.15*atr) & (bars["close"]>=low)
            direction = up.astype(int)-down.astype(int)
            strong = ((up & (bars["close"]>bars["open"]) & (close_location>=2/3))|
                      (down & (bars["close"]<bars["open"]) & (close_location<=1/3)))
            for family, eligible in (("reclaim",direction!=0),("strong-close",strong)):
                keep = shared & eligible.to_numpy()
                all_signals[horizon,lookback,family] = (indices[keep],atr.to_numpy()[keep],direction.to_numpy()[keep])
    return all_signals


def trade_events(frame, groups):
    times = frame.index.asi8//MINUTE
    arrays = (times,*(frame[name].to_numpy() for name in ("open","high","low","spread","roll")))
    profiles = []
    events = defaultdict(list)
    for (horizon,length,family),(indices,atr,sides) in groups.items():
        for sl,tp,hold_bars in product((1.3,1.8),(2.,3.5),(4,8)):
            contract = len(profiles)
            hold = hold_bars*horizon
            profiles.append({"minutes":horizon,"lookback":length,"family":family,"stop_atr":sl,
                             "target_r":tp,"hold_minutes":hold,"raw":len(indices)})
            for side in (1,-1):
                mask = sides==side
                subset = indices[mask]
                paired = [price_shadow(*arrays,subset,atr[mask],side,sl,tp,hold,*cost) for cost in SCENARIOS]
                for j, i in enumerate(subset):
                    ends = tuple(int(item[0][j]) for item in paired)
                    net = tuple(float(item[1][j]) for item in paired)
                    events[int(times[i])].append((contract,ends,net))
    return profiles,events


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--xau",type=Path,required=True)
    args.add_argument("--output",type=Path,required=True)
    opts = args.parse_args()
    xau = load_market(opts.xau,["open","high","low","close","spread","roll"])
    groups = signals(xau,CUT)
    profiles, events = trade_events(xau,groups)
    choices, fills = run_policy(events)
    prefix = {}
    for cutoff in PREFIXES:
        truncated = xau[xau.index<cutoff]
        prefix_groups = signals(truncated,cutoff)
        for key,(indices,atr,side) in groups.items():
            before = indices<len(truncated)
            if any(not np.array_equal(a[before],b) for a,b in zip((indices,atr,side),prefix_groups[key])):
                raise ValueError(f"Physical signal prefix mismatch for {cutoff}, {key}")
        _, earlier = trade_events(truncated,prefix_groups)
        earlier_choices,_ = run_policy(earlier)
        if earlier_choices != [row for row in choices if row[0]<cutoff.value//MINUTE]:
            raise ValueError(f"Physical selection prefix mismatch at {cutoff}")
        prefix[cutoff.isoformat()] = dict(raw=sum(len(x[0]) for x in prefix_groups.values()),choices=len(earlier_choices))
    sample = {"full":fills,"2012_to_2018":[[r for r in f if r[0]<SPLIT] for f in fills],
              "2019_to_2026":[[r for r in f if r[0]>=SPLIT] for f in fills]}
    stats = {k:[metrics(rows) for rows in v] for k,v in sample.items()}
    wide = stats["full"][-1]
    promotion = (wide["n"]>=180 and (wide["profit_factor"] or 0)>=1.10
                 and all(x["log_growth_at_one_percent"]>0 for x in stats["full"])
                 and all(stats[k][-1]["log_growth_at_one_percent"]>0 for k in ("2012_to_2018","2019_to_2026")))
    result = dict(status="NATIVE_TRIAL_ELIGIBLE" if promotion else "CAUSAL_SHADOW_TERMINAL_NO_PROMOTION",
                  scope="Single non-overlapping shadow lane per cost, without unified-wallet or broker accounting",
                  input_sha256=CANONICAL[opts.xau.name],source_sha256=digest(Path(__file__)),
                  prefix=prefix,contracts=profiles,unique_minutes=len(events),
                  contract_opportunities=sum(len(v) for v in events.values()),
                  selected_decisions=len(choices),cost_scenarios=SCENARIOS,windows=stats)
    opts.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:result[k] for k in ("status","unique_minutes","prefix","selected_decisions","windows")}),flush=True)


if __name__ == "__main__":
    main()
