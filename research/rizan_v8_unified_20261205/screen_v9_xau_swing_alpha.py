"""Paired chronological XAU sleeve screening on verified modeled M1 prices."""
import argparse
from collections import defaultdict, deque
import heapq
from itertools import product
import json
import math
from pathlib import Path

from numba import njit
import numpy as np
import pandas as pd

from run_replay import CANONICAL, digest

MINUTE = 60_000_000_000
FIRST = pd.Timestamp("2012-01-01", tz="UTC")
CUT = pd.Timestamp("2026-11-13T03:00:00Z")
PREFIX = pd.Timestamp("2016-01-01", tz="UTC")
SCENARIOS = ((1, 1), (2, 1), (2, 2))
FRACTION = .01


def closed_bars(frame, horizon):
    step = pd.Timedelta(minutes=horizon)
    group = frame.resample(step)
    b = group.agg({"open":"first","high":"max","low":"min","close":"last"}).dropna()
    b["count"] = group["close"].count()
    b = b[b["count"] >= (180 if horizon == 240 else 600)].copy()
    previous = b["close"].shift().fillna(b["open"])
    tr = pd.concat([b["high"]-b["low"], (b["high"]-previous).abs(),
                    (b["low"]-previous).abs()], axis=1).max(axis=1)
    b["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()
    b["fast"] = b["close"].ewm(span=20, adjust=False).mean()
    b["slow"] = b["close"].ewm(span=80, adjust=False).mean()
    b.index += step
    return b


def opportunities(frame, cutoff):
    times = frame.index.asi8 // MINUTE
    all_groups = {}
    for horizon in (240, 1440):
        bars = closed_bars(frame, horizon)
        b = bars[(bars.index < cutoff)].copy()
        clock = b.index.asi8 // MINUTE
        ix = np.searchsorted(times, clock)
        existing = ix < len(times)
        index = np.minimum(ix, len(times)-1)
        age = times[index]-clock
        dates = frame.index[index]
        common = (existing & (age >= 0) & (age <= 120) & (dates < cutoff) &
                  (dates.dayofweek < 5) & ((dates.dayofweek != 4) | (dates.hour < 22)) &
                  (b.index >= FIRST) & (np.arange(len(b)) >= 100) & (b["atr"].to_numpy() > 0))
        atr = b["atr"]
        compressed = atr.shift(1) < atr.shift(1).rolling(60, min_periods=40).median() * .9
        for side in (1,-1):
            prices = b["high"] if side > 0 else -b["low"]
            cross = side*b["close"]
            prior_close = cross.shift()
            forward = side*(b["close"]-b["open"]) > 0
            for window in (10,20,40):
                level = prices.shift(1).rolling(window).max()
                breakout = (cross > level + .025*atr) & (prior_close <= level) & forward
                for filter_name, conditions in (("breakout",breakout),("compressed",breakout & compressed)):
                    keep = common & conditions.to_numpy()
                    all_groups[(horizon,filter_name,window,side)] = (index[keep],atr.to_numpy()[keep])
            trend = (side*(b["fast"]-b["slow"]) > 0) & (side*b["slow"].diff(10) > 0)
            extreme = b["low"] if side > 0 else b["high"]
            recovery = (side*(extreme-b["fast"]) <= 0) & (side*(b["close"]-b["fast"]) > 0)
            opposite = b["high"].shift() if side > 0 else b["low"].shift()
            pullback = trend & recovery & forward & (side*(b["close"]-opposite) > 0)
            keep = common & pullback.to_numpy()
            all_groups[(horizon,"pullback",20,side)] = (index[keep],atr.to_numpy()[keep])
    return all_groups


@njit(cache=True)
def price_shadow(t, o, h, l, spread, roll, entries, atr, direction, sl, tp, hold, cost, quote):
    exits = np.full(len(entries), -1, dtype=np.int64)
    rtn = np.zeros(len(entries))
    slip = .1*cost
    commission = .12*cost
    for j in range(len(entries)):
        i = entries[j]
        initial_spread = spread[i]*quote
        entry = o[i] + (initial_spread if direction == 1 else 0.) + direction*slip
        distance = atr[j]*sl
        deadline = t[i]+hold
        stop = entry-direction*distance
        target = entry+direction*distance*tp
        for k in range(i,len(t)):
            offset = spread[k]*quote if direction == -1 else 0.
            opening = o[k]+offset
            bad = (l[k] if direction==1 else h[k])+offset
            good = (h[k] if direction==1 else l[k])+offset
            if direction*(opening-stop) <= 0:
                raw = opening
            elif direction*(opening-target) >= 0:
                raw = target
            elif t[k] >= deadline:
                raw = opening
            elif direction*(bad-stop) <= 0:
                raw = stop
            elif direction*(good-target) >= 0:
                raw = target
            else:
                continue
            financing = max(0,roll[k]-roll[i])*cost
            rtn[j] = (direction*(raw-entry)-slip-commission-financing)/(distance+slip+commission)
            exits[j] = t[k] + 1
            break
    return exits,rtn


def trials(frame, cutoff):
    groups = opportunities(frame,cutoff)
    times = frame.index.asi8 // MINUTE
    arrays = (times,) + tuple(frame[key].to_numpy() for key in ("open","high","low","spread","roll"))
    events = defaultdict(list)
    profiles = []
    for key,(indices,atr) in groups.items():
        horizon, family, window, direction = key
        holds = (2,5) if horizon==240 else (5,10)
        for sl,tp,days in product((1.3,2.),(4.,8.),holds):
            contract = len(profiles)
            paired = [price_shadow(*arrays,indices,atr,direction,sl,tp,days*1440,*scenario)
                      for scenario in SCENARIOS]
            profiles.append({"minutes":horizon,"family":family,"lookback":window,"direction":direction,
                             "stop_atr":sl,"target_r":tp,"hold_days":days,"signals":len(indices)})
            for j,i in enumerate(indices):
                ends = tuple(int(x[0][j]) for x in paired)
                returns = tuple(float(x[1][j]) for x in paired)
                events[int(times[i])].append((contract,ends,returns))
    return groups,profiles,events


def run_policy(events):
    sample = defaultdict(lambda:deque(maxlen=48))
    queue = []
    choices = []
    fills = [[],[],[]]
    busy_until = [-1,-1,-1]
    for t,options in sorted(events.items()):
        while queue and queue[0][0] < t:
            _,contract,past = heapq.heappop(queue)
            sample[contract].append(past)
        available = []
        for contract,ends,returns in options:
            settled = sample[contract]
            if len(settled) >= 24:
                values = np.log(np.maximum(.001,1+FRACTION*np.array(settled)))
                score = float((values.mean(axis=0)-values.std(axis=0,ddof=1)/math.sqrt(len(values))).min())
                if score > 0:
                    available.append((score,-contract,ends,returns))
            if min(ends) >= 0:
                heapq.heappush(queue,(max(ends),contract,returns))
        if not available:
            continue
        _,rank,ends,returns = max(available)
        choices.append((t,-rank))
        for cost,(end,result) in enumerate(zip(ends,returns)):
            if t >= busy_until[cost] and end >= 0:
                busy_until[cost]=end
                fills[cost].append((t,end,result))
    return choices,fills


def metrics(rows):
    r = np.asarray([x[2] for x in rows])
    losses = float(-r[r<0].sum())
    return {"n":len(rows),"profit_factor":float(r[r>0].sum())/losses if losses>0 else None,
            "sum_r":float(r.sum()),"log_growth_at_one_percent":float(np.log(np.maximum(.001,1+FRACTION*r)).sum())}


def main(args):
    if digest(args.input)!=CANONICAL["xau_2012_2026.csv"]:
        raise ValueError("Unverified market input")
    frame = pd.read_csv(args.input, usecols=["timestamp","open","high","low","close","spread","roll"],
                        parse_dates=["timestamp"],date_format="ISO8601").set_index("timestamp")
    if not frame.index.is_monotonic_increasing or not frame.index.is_unique or (frame["spread"] < 0).any():
        raise ValueError("Invalid market chronology or quotes")
    groups,profiles,events=trials(frame,CUT)
    pre_data=frame[frame.index<PREFIX]
    pre_groups,_,pre_events=trials(pre_data,PREFIX)
    prefix_rows=0
    for key,(i,atr) in groups.items():
        k=i<len(pre_data)
        j,atr_pre=pre_groups[key]
        if not np.array_equal(i[k],j) or not np.array_equal(atr[k],atr_pre):
            raise ValueError(f"Physical raw prefix mismatch: {key}")
        prefix_rows += len(j)
    choices,fills=run_policy(events)
    policy_pre,_=run_policy(pre_events)
    cut = PREFIX.value//MINUTE
    if [x for x in choices if x[0]<cut]!=policy_pre:
        raise ValueError("Physical online selection prefix differs")
    split = pd.Timestamp("2019-01-01",tz="UTC").value//MINUTE
    windows = {"full":fills, "2012_to_2018":[[x for x in r if x[0]<split] for r in fills],
               "2019_to_2026":[[x for x in r if x[0]>=split] for r in fills]}
    measured={window:[metrics(x) for x in rows] for window,rows in windows.items()}
    stress=measured["full"][-1]
    qualifies = (stress["n"]>=100 and stress["profit_factor"] is not None and stress["profit_factor"]>=1.1 and
                 all(x["log_growth_at_one_percent"]>0 for x in measured["full"]) and
                 all(measured[name][-1]["log_growth_at_one_percent"]>0
                     for name in ("2012_to_2018","2019_to_2026")))
    out={"classification":"CAUSAL_PAIRED_SHADOW_SCREEN_NOT_NATIVE","input_sha256":CANONICAL["xau_2012_2026.csv"],
         "source_sha256":digest(Path(__file__)),"raw_families":len(groups),"contracts":len(profiles),
         "computation":{"events":len(events),"contract_candidates":sum(len(x) for x in events.values()),
                        "evaluated_costs":len(SCENARIOS),"product_candidates":profiles},
         "prefix":{"cutoff":PREFIX.isoformat(),"raw_rows_equal":prefix_rows,
                   "online_decisions_equal":len(policy_pre)},
         "selected_events":len(choices),"costs":SCENARIOS,"windows":measured,
         "passes_predeclared_native_trial_gate":qualifies}
    args.output.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:out[k] for k in ("contracts","prefix","selected_events","windows",
                                        "passes_predeclared_native_trial_gate")}),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--input", type=Path,required=True)
    p.add_argument("--output", type=Path,required=True)
    main(p.parse_args())
