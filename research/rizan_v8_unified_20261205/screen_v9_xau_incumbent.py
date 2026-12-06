"""Attribute archived admission and screen a distinct causal incumbent price filter."""
import argparse
from collections import defaultdict, deque
import heapq
import json
from pathlib import Path

from numba import njit
import numpy as np
import pandas as pd

from audit_v9_growth import FROZEN_XAU_TAPE
from run_replay import CANONICAL, digest
from screen_v9_xau_swing_alpha import MINUTE, SCENARIOS, metrics

PREFIXES = tuple(pd.Timestamp(f"{year}-01-01T00:00:00Z") for year in (2016,2023))
SPLIT = pd.Timestamp("2019-01-01T00:00:00Z")


def load(path, extra):
    return pd.read_csv(path,usecols=["timestamp","open","high","low","close",*extra],
        parse_dates=["timestamp"],date_format="ISO8601").set_index("timestamp")


def features(frame, times):
    result = []
    for step in (60,240):
        interval = pd.Timedelta(minutes=step)
        groups = frame.resample(interval)
        bars = groups.agg({"open":"first","high":"max","low":"min","close":"last"}).dropna()
        bars["size"] = groups["close"].count()
        bars["ret"] = np.log(bars["close"]/bars["close"].shift(1))
        bars["range"] = np.log(bars["high"]/bars["low"])
        delta = bars["high"]-bars["low"]
        bars["loc"] = (bars["close"]-bars["low"])/delta.replace(0,np.nan)-.5
        bars.loc[bars["size"]<step, ["ret","range","loc"]] = np.nan
        bars.index += interval
        ix = bars.index.get_indexer(times,method="pad",tolerance=2*interval)
        data = bars[["ret","range","loc"]].to_numpy()[np.maximum(0,ix)]
        data[ix<0] = np.nan
        result.append(data)
    return result


@njit(cache=True)
def label(t,o,h,l,spread,roll,indices,directions,atr,anchor,cost,quote):
    result = np.full(len(indices), np.nan)
    ends = np.full(len(indices),-1,dtype=np.int64)
    slip,fees = .1*cost,.12*cost
    for j in range(len(indices)):
        i=indices[j]
        side=directions[j]
        entry=o[i]+(spread[i]*quote if side>0 else 0)+side*slip
        base=anchor[j]+(spread[i]*quote if side<0 else 0)
        distance=max(.5,2.4*atr[j],side*(entry-base))
        stop,target=entry-side*distance,entry+side*distance*4.5
        deadline=min(t[i]+480,t[i]//1440*1440+1199)
        for k in range(i,len(t)):
            shift=spread[k]*quote if side<0 else 0
            opening=o[k]+shift
            adverse=(l[k] if side>0 else h[k])+shift
            favorable=(h[k] if side>0 else l[k])+shift
            if side*(opening-stop)<=0:
                raw=opening
            elif side*(opening-target)>=0:
                raw=target
            elif t[k]>=deadline:
                raw=opening
            elif side*(adverse-stop)<=0:
                raw=stop
            elif side*(favorable-target)>=0:
                raw=target
            else:
                continue
            funding=max(0,roll[k]-roll[i])*cost
            result[j]=(side*(raw-entry)-slip-fees-funding)/(distance+slip+fees)
            ends[j]=t[k]+1
            break
    return ends,result


def build(x,e,source):
    ix=x.index.get_indexer(pd.DatetimeIndex([item["At"] for item in source]))
    found=ix>=0
    indices=ix[found]
    signals=[item for item,match in zip(source,found) if match]
    times=x.index[indices]
    t=times.asi8//MINUTE
    side=np.array([s["Side"] for s in signals])
    atr=np.array([s["Atr"] for s in signals])
    anchor=np.array([s["Anchor"] for s in signals])
    xh,x4=features(x,times)
    eh,e4=features(e,times)
    x_input=np.column_stack([side*xh[:,0],side*x4[:,0],x4[:,1],side*xh[:,2]])
    joint=np.column_stack([x_input,side*eh[:,0],side*e4[:,0]])
    args=(x.index.asi8//MINUTE,*(x[k].to_numpy() for k in ("open","high","low","spread","roll")))
    outcomes=[label(*args,indices,side,atr,anchor,*cost) for cost in SCENARIOS]
    exits=np.column_stack([q[0] for q in outcomes])
    returns=np.column_stack([q[1] for q in outcomes])
    # Historical flags are returned solely for read-only attribution, outside score inputs.
    flags=np.where(side>0,x["buy_ok"].to_numpy()[indices],x["sell_ok"].to_numpy()[indices])==1
    return (t,side,x_input,joint,exits,returns,flags), len(source)-len(t)


def online(time,side,features,exits,returns):
    if np.any(np.diff(time)<=0):
        raise ValueError("Causal scoring requires strictly increasing signal times")
    pending=[]
    history=defaultdict(lambda:deque(maxlen=512))
    saved=[]
    fills=[[],[],[]]
    occupied=[-1,-1,-1]
    for i,t in enumerate(time):
        while pending and pending[0][0]<t:
            _,index=heapq.heappop(pending)
            history[side[index]].append(index)
        if not np.isfinite(features[i]).all():
            continue
        train=history[side[i]]
        if len(train)>=32:
            a=np.array(train,dtype=int)
            group=features[a]
            std=np.maximum(group.std(axis=0),1e-9)
            distance=np.square((group-features[i])/std).sum(axis=1)
            nearest=[]
            days=set()
            for j in a[np.argsort(distance,kind="stable")]:
                day=time[j]//1440
                if day not in days:
                    nearest.append(j)
                    days.add(day)
                    if len(nearest)==32:
                        break
            if len(nearest)==32:
                log=np.log(np.maximum(.001,1+.01*returns[nearest]))
                robust=log.mean(axis=0)-log.std(axis=0,ddof=1)/np.sqrt(len(nearest))
                if min(robust)>0:
                    saved.append(int(t))
                    for cost,(end,value) in enumerate(zip(exits[i],returns[i])):
                        if t>=occupied[cost] and end>=0:
                            occupied[cost]=end
                            fills[cost].append((int(t),int(end),float(value)))
        if min(exits[i])>=0 and np.isfinite(returns[i]).all():
            heapq.heappush(pending,(int(max(exits[i])),i))
    return saved,fills


def measures(rows):
    split = SPLIT.value//MINUTE
    out={}
    for name,test in (("full",lambda _:True),("2012_to_2018",lambda t:t<split),
                      ("2019_to_2026",lambda t:t>=split)):
        out[name]=[metrics([row for row in s if test(row[0])]) for s in rows]
    return out


def main(a):
    if digest(a.tape)!=FROZEN_XAU_TAPE:
        raise ValueError("Unexpected XAU raw tape hash")
    for path in (a.xau,a.eur):
        if digest(path)!=CANONICAL[path.name]:
            raise ValueError("Unexpected canonical market data")
    cache=json.loads(a.tape.read_text())["Signals"]
    order_reversals=sum(a["At"]>=b["At"] for a,b in zip(cache,cache[1:]))
    source=sorted(cache,key=lambda s:pd.Timestamp(s["At"]))
    if len({s["At"] for s in source})!=len(source):
        raise ValueError("Duplicate incumbent signal timestamp")
    xau=load(a.xau,["spread","roll","buy_ok","sell_ok"])
    eur=load(a.eur,[])
    full,missing=build(xau,eur,source)
    prefixes={}
    for cutoff in PREFIXES:
        keep=[s for s in source if pd.Timestamp(s["At"])<cutoff]
        prefixes[cutoff],_=build(xau[xau.index<cutoff],eur[eur.index<cutoff],keep)
    t,side,x,joint,exits,r,flags=full
    models={}
    for name,column,values in (("xau",2,x),("xau_eur",3,joint)):
        decisions,rows=online(t,side,values,exits,r)
        matched={}
        for cutoff,prefix in prefixes.items():
            dpre,_=online(prefix[0],prefix[1],prefix[column],prefix[4],prefix[5])
            if [v for v in decisions if v<cutoff.value//MINUTE]!=dpre:
                raise ValueError(f"Market prefix decision mismatch in {name}, {cutoff}")
            matched[cutoff.isoformat()]=len(dpre)
        stats=measures(rows)
        worst=stats["full"][-1]
        passes=(worst["n"]>=100 and worst["profit_factor"] is not None and worst["profit_factor"]>=1.1
                and all(z["log_growth_at_one_percent"]>0 for z in stats["full"])
                and all(stats[period][-1]["log_growth_at_one_percent"]>0
                        for period in ("2012_to_2018","2019_to_2026")))
        models[name]={"signals":len(decisions),"prefix_decisions_matched":matched,
                     "stats":stats,"passes_native_trial_gate":passes}
    attribution={}
    for name,selected in (("archived_flag_true",flags),("archived_flag_false",~flags)):
        cohorts=[[(at,end,value) for at,end,value,keep in zip(t,exits[:,cost],r[:,cost],selected)
                  if keep and end>=0] for cost in range(len(SCENARIOS))]
        attribution[name]=measures(cohorts)
    result={"classification":"HISTORICAL_COHORTS_AND_CAUSAL_SHADOW_SCREEN_NO_NATIVE",
            "raw_opportunities":len(source),"no_exact_market_timestamp":missing,
            "raw_cache_adjacency_reversals":order_reversals,"chronologically_sorted_before_scoring":True,
            "scenarios":SCENARIOS,"archived_flags_used_for_training":False,
            "tape_sha256":FROZEN_XAU_TAPE,"input_sha256":{p.name:CANONICAL[p.name] for p in (a.xau,a.eur)},
            "scope_of_prefix":"Physically truncated market prices and frozen raw-candidate prefix","source_sha256":digest(Path(__file__)),
            "archived_read_only":attribution,"independent_price_models":models}
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("xau","eur","tape","output"):
        p.add_argument(f"--{name}",type=Path,required=True)
    main(p.parse_args())
