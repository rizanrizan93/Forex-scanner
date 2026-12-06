"""Decode original 10512 geometries and select contracts by matured paired outcomes."""
import argparse
from collections import Counter, defaultdict, deque
import heapq
import json
from pathlib import Path

import numpy as np
import pandas as pd

from prepare_v9_cp17b import definitions
from restore_source15 import PIN, FREEZE, git_file
from run_replay import CANONICAL, SIGNALS, digest, verify


def original_bank(current):
    raw = json.loads(git_file(f"{FREEZE}/profiles.json"))[0]["Seed"]["Modules"]
    bank = defaultdict(list)
    records = []
    for family,current_contract in sorted(current.items()):
        default = dict(current_contract, Id=2000+100*family)
        bank[family].append(default)
        records.append({"family":family,"frozen_id":None,"contract":default})
    for m in raw:
        family, slot = divmod(m["Id"]-1,4)
        family, slot = family+1, slot+1
        if family not in current:
            continue
        decoded = dict(m, Id=2000+100*family+slot)
        if any(all(c[k]==decoded[k] for k in ("Sl","Tp","Hold","Risk")) for c in bank[family]):
            continue
        bank[family].append(decoded)
        records.append({"family":family,"frozen_id":m["Id"],"contract":decoded})
    return dict(bank), records


def score(history, risk):
    legs = np.asarray(history[-64:]) if isinstance(history,list) else np.asarray(list(history))
    wealth = 1+risk*legs
    if not (wealth>0).all():
        return float("-inf")
    growth = np.log(wealth)
    return float((growth.mean(axis=0)-growth.std(axis=0,ddof=1)/np.sqrt(len(growth))).min())


def choose(q, d, sid, bank, model):
    t = d.index.asi8//60_000_000_000
    o,h,l = [d[k].to_numpy() for k in ("open","high","low")]
    sp = d["spread"].to_numpy() if sid else np.full(len(d),.00001)
    shadow, risks = model["shadow"], model["risks"]
    history = defaultdict(lambda:deque(maxlen=64))
    queue = []
    z=q.copy()
    selected = {family:items[0] for family, items in bank.items()}
    choices, transitions = Counter(), 0
    for i,x in enumerate(q):
        at, family = int(x["t"]), int(x["trend"]) >> 8
        while queue and queue[0][0] < at:
            _,_,k,a,b = heapq.heappop(queue)
            history[k].append((a,b))
        best = selected[family]
        eligible = [m for m in bank[family] if len(history[m["Id"]])>=24]
        if eligible:
            values = {m["Id"]:score(history[m["Id"]],risks[m["Risk"]]) for m in eligible}
            winner = max(eligible,key=lambda m:(values[m["Id"]],-m["Id"]))
            if values[winner["Id"]] > values.get(best["Id"],float("-inf")) + .001:
                best = winner
        transitions += best["Id"] != selected[family]["Id"]
        selected[family] = best
        choices[str(best["Id"])]+=1
        z["trend"][i] = best["Id"]*256 + (int(x["trend"])&255)
        j = int(np.searchsorted(t,at))
        if j == len(t) or t[j] != at:
            raise ValueError(f"No native market bar at signal {at}")
        side, atr, anchor = int(x["side"]), float(x["atr"]), float(x["anchor"])
        for m in bank[family]:
            if len(bank[family]) == 1:
                continue
            sl,tp,hold = [.35,.75,1.25][m["Sl"]],[1.5,2,3,4,5,8][m["Tp"]],[30,60,120,240,480][m["Hold"]]
            a,n=shadow(t,o,h,l,sp,j,side,atr,anchor,sid,sl,tp,hold,1)
            b,s=shadow(t,o,h,l,sp,j,side,atr,anchor,sid,sl,tp,hold,2)
            if np.isfinite(n) and np.isfinite(s):
                heapq.heappush(queue,(max(a,b),i,m["Id"],float(n),float(s)))
    return z, dict(rows=len(z),transitions=transitions,choices=dict(choices))


def prepare(inputs, source, output):
    verify(inputs,CANONICAL)
    verify(source,SIGNALS)
    model, selector, shadow = definitions()
    bank, catalog = original_bank(model["mods"])
    output.mkdir(parents=True)
    cutoff=pd.Timestamp("2016-01-01T00:00:00Z")
    metrics={}
    for sid,name in enumerate(("eur","xau")):
        fields=["timestamp","open","high","low"] + (["spread"] if sid else [])
        d=pd.read_csv(inputs/f"{name}_2012_2026.csv",usecols=fields,
            parse_dates=["timestamp"],date_format="ISO8601").set_index("timestamp")
        file=f"source15_symbol{sid}.bin"
        q=np.fromfile(source/file,dtype=model["DT"])
        case, result=choose(q,d,sid,bank,model)
        before=q["t"]<cutoff.value//60_000_000_000
        truncated,_=choose(q[before],d[d.index<cutoff],sid,bank,model)
        if (truncated.tobytes()!=case[before].tobytes() or
            not all(np.array_equal(q[k],case[k]) for k in q.dtype.names if k!="trend") or
            not np.array_equal(q["trend"]&255,case["trend"]&255)):
            raise ValueError(f"Non-invariant selection or changed signal geometry for {name}")
        case.tofile(output/file)
        metrics[file]={**result,"prefix_rows":len(truncated),"sha256":digest(output/file)}
    info={"canonical":CANONICAL,"original_source15":SIGNALS,"frozen_source_commit":PIN,
          "decoder":f"{FREEZE}/restore_10512.py","shadow_sha256":digest(shadow),
          "physical_prefix_exact":True,"catalog":catalog,"tapes":metrics}
    (output/"manifest.json").write_text(json.dumps(info,indent=2)+"\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for name in ("inputs","source15","output"):
        p.add_argument(f"--{name}",type=Path,required=True)
    a=p.parse_args()
    prepare(a.inputs,a.source15,a.output)
