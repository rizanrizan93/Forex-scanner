#!/usr/bin/env python3
"""Offline research gate. Never import in trading/strategy routing.
Historical donor envelope is an aspirational comparator, not a deployable strategy.
Candidate arms must be evaluated independently on common data and cost conventions.
"""
import json, math, sys
from pathlib import Path
BASE=Path(__file__).with_name("CP197_BASELINE.json")
def check(candidate, baseline):
    donors=baseline["protected_donors"]
    expected={(y,c) for y in range(2012,2027) for c in (1,2)}
    floor={}
    for donor in donors.values():
        for y,n,s in donor["rolling"]:
            for c,v in [(1,n),(2,s)]:
                floor[y,c]=max(floor.get((y,c),0),v)
    for r in baseline["new_replay_2026_CP136A"]:
        key=(2026,r["cost"]);floor[key]=max(floor.get(key,0),r["balance"])
    by={}; failures=[]; regressions=[]
    for row in candidate.get("rolling",[]):
        key=(row.get("start"),row.get("cost"))
        if key not in expected or key in by:
            failures.append(f"invalid duplicate/unexpected {key}");continue
        by[key]=row
        for m in ("balance","dd","mc_p95","margin"):
            v=row.get(m)
            if not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v):
                failures.append(f"{key} missing {m}");break
        else:
            if row["balance"]<floor[key]:
                regressions.append({"start":key[0],"cost":key[1],"balance":row["balance"],"historical_envelope":floor[key]})
            if not (0<=row["dd"]<60 and 0<=row["mc_p95"]<60 and 0<=row["margin"]<=50):
                failures.append(f"{key} risk")
            if (key[0]<=2021 and row["balance"]<1e6) or (key[0]>=2022 and row["balance"]<=100):
                failures.append(f"{key} growth")
        if row.get("receipt_valid") is not True or row.get("common_data_verified") is not True:
            failures.append(f"{key} input/receipt unverified")
        for m in ("runtime_sha256","config_sha256"):
            if not isinstance(row.get(m),str) or len(row[m])!=64: failures.append(f"{key} missing {m}")
    if expected-set(by):failures.append(f"missing {len(expected-set(by))} rolling arms")
    for m in ("runtime_sha256","config_sha256"):
        if len({r.get(m) for r in by.values()})!=1:failures.append(f"mixed {m}")
    full=candidate.get("continuous",[])
    if len(full)!=2 or {r.get("cost") for r in full}!={1,2}:failures.append("missing continuous cost pair")
    else:
        for r in full:
            cost=r["cost"]
            if not all(isinstance(r.get(m),(int,float)) and not isinstance(r[m],bool) and math.isfinite(r[m]) for m in ("balance","dd","mc_p95","margin")):
                failures.append(f"continuous {cost} missing metrics");continue
            if not (r["balance"]>=1e10 and 0<=r["dd"]<60 and 0<=r["mc_p95"]<60 and 0<=r["margin"]<=50):
                failures.append(f"continuous {cost} target")
            if r.get("receipt_valid") is not True or r.get("common_data_verified") is not True:
                failures.append(f"continuous {cost} input/receipt unverified")
            for m in ("runtime_sha256","config_sha256"):
                if {r.get(m)}!={x.get(m) for x in by.values()}:failures.append(f"continuous {cost} mixed {m}")
    if candidate.get("calendar_free_verified") is not True or candidate.get("causal_prefix_verified") is not True:
        failures.append("causality or calendar independence unverified")
    return {"rolling_complete":len(by),"historical_envelope_regressions":regressions,"hard_gate_failures":failures,"eligible_for_historical_promotion":not failures and not regressions,"live_certification":False}
def selftest(baseline):
    assert not check({},baseline)["eligible_for_historical_promotion"]
    h="a"*64
    rows=[dict(start=y,cost=c,balance=1e9,dd=40,mc_p95=50,margin=45,receipt_valid=True,common_data_verified=True,runtime_sha256=h,config_sha256=h) for y in range(2012,2027) for c in (1,2)]
    d=dict(rolling=rows,continuous=[dict(rows[0],cost=c,balance=1e10) for c in (1,2)],calendar_free_verified=True,causal_prefix_verified=True)
    assert check(d,baseline)["eligible_for_historical_promotion"]
    rows[0]["balance"]=100
    assert not check(d,baseline)["eligible_for_historical_promotion"]
    rows[0]["balance"]=1e9;rows[-1]["mc_p95"]=60
    assert not check(d,baseline)["eligible_for_historical_promotion"]
    print("CP197 regression gate self-test passed (synthetic inputs only)")
if __name__=="__main__":
    b=json.loads(BASE.read_text())
    if sys.argv[1]=="--selftest":selftest(b)
    else:
        result=check(json.loads(Path(sys.argv[1]).read_text()),b)
        print(json.dumps(result,indent=2))
        sys.exit(0 if result["eligible_for_historical_promotion"] else 1)
