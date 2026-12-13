#!/usr/bin/env python3
"""CP194: strict universal qualification of independently completed native replay arms.
Input is a JSON object with metadata and arms; no trading decisions use a start year.
Required arm fields: start,end,cost,kind (rolling/continuous),balance,dd,mc,margin,
initial,leverage,config_sha256,runtime_sha256,receipt_sha256,exit_code,errors,
open,forced,contributions,ledger_residual,actual_cutoff,causal_prefix_pass.
All arms must use the same configuration hash (excluding Id/Year/EndYear) and
runtime hash. Dates must come from verified receipts, not requested horizons.
A historical pass is not a LIVE certification or a guarantee of future returns.
"""
import json, sys, math, re
STARTS=range(2012,2027)
CUTOFF="2026-10-09"
def qualify(doc):
    errors=[]; by={}; arms=doc.get("arms",[])
    expected={(y,min(y+4,2026),c,"rolling") for y in STARTS for c in (1,2)}
    expected|={(2012,2026,c,"continuous") for c in (1,2)}
    profiles=set(); runtimes=set(); complete=[]; partial=[]; continuous=[]
    def fail(msg): errors.append(msg)
    def validnum(a,k):
        v=a.get(k)
        return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
    def hashok(v): return isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) is not None
    for a in arms:
        k=(a.get("start"),a.get("end"),a.get("cost"),a.get("kind"))
        if k not in expected or k in by: fail(f"unexpected/duplicate {k}");continue
        by[k]=a
        if not all(validnum(a,n) for n in ("balance","dd","mc","margin","initial","leverage","contributions","ledger_residual")):
            fail(f"{k}: missing/nonfinite financial metric");continue
        if not all(hashok(a.get(n)) for n in ("config_sha256","runtime_sha256","receipt_sha256")):
            fail(f"{k}: missing source identity")
        else:
            profiles.add(a["config_sha256"]);runtimes.add(a["runtime_sha256"])
        if a["initial"]!=100 or a["contributions"]!=100 or a["leverage"]!=200:
            fail(f"{k}: capital/leverage mismatch")
        if abs(a["ledger_residual"])>max(1e-6,abs(a["balance"])*1e-10): fail(f"{k}: ledger residual")
        if any(a.get(n)!=0 for n in ("exit_code","errors","open","forced")): fail(f"{k}: incomplete/invalid execution")
        if a.get("causal_prefix_pass") is not True: fail(f"{k}: causal prefix unproven")
        if not (0<=a["dd"]<60 and 0<=a["mc"]<60 and 0<=a["margin"]<=50): fail(f"{k}: risk gate")
        cutoff=a.get("actual_cutoff","")
        if not isinstance(cutoff,str) or len(cutoff)<10: fail(f"{k}: missing actual cutoff")
        elif k[1]==2026 and cutoff[:10]!=CUTOFF: fail(f"{k}: cutoff mismatch")
        elif k[1]<2026 and (cutoff[:4]!=str(k[1]) or cutoff[5:7]!="12" or cutoff[8:10]<"28"): fail(f"{k}: incomplete five-year horizon")
        if k[3]=="continuous":
            continuous.append(a["balance"])
            if a["balance"]<10_000_000_000: fail(f"{k}: continuous growth target")
        elif k[0]<=2021:
            complete.append(a["balance"])
            if a["balance"]<1_000_000: fail(f"{k}: full five-year target")
        else:
            partial.append(a["balance"])
            if a["balance"]<=100: fail(f"{k}: partial start not profitable")
    if expected-by.keys(): fail(f"missing {len(expected-by.keys())} arms")
    if len(profiles)!=1 or len(runtimes)!=1: fail("non-unified or missing config/runtime")
    # Calendar prohibition applies to strategy selection, not normal session/weekend handling.
    if doc.get("calendar_free_verified") is not True: fail("calendar-year admission still unverified")
    if doc.get("shared_wallet_verified") is not True: fail("shared wallet unverified")
    if doc.get("no_artificial_cap_verified") is not True: fail("uncapped equity unverified")
    def gm(v): return math.exp(sum(math.log(x) for x in v)/len(v)) if v and all(x>0 for x in v) else None
    historical_pass=not errors
    live_pass=historical_pass and all(doc.get(k) is True for k in ("prospective_holdout_pass","controller_in_loop_mc_pass","broker_capacity_pass","cbot_native_parity_pass"))
    return dict(expected_arms=len(expected),provided_arms=len(by),complete_full5_arms=len(complete),partial_arms=len(partial),full5_min=min(complete,default=None),full5_geomean=gm(complete),partial_min=min(partial,default=None),partial_geomean=gm(partial),continuous_min=min(continuous,default=None),historical_pass=historical_pass,live_pass=live_pass,failures=errors)
def selftest():
    h="a"*64;rows=[]
    for start,end,cost,kind in [(y,min(y+4,2026),c,"rolling") for y in STARTS for c in (1,2)]+[(2012,2026,c,"continuous") for c in (1,2)]:
        rows.append(dict(start=start,end=end,cost=cost,kind=kind,balance=10_000_000_000 if kind=="continuous" else 1_000_000 if start<=2021 else 101,dd=40,mc=55,margin=49,initial=100,leverage=200,config_sha256=h,runtime_sha256=h,receipt_sha256=h,exit_code=0,errors=0,open=0,forced=0,contributions=100,ledger_residual=0,actual_cutoff=CUTOFF if end==2026 else f"{end}-12-30",causal_prefix_pass=True))
    doc=dict(arms=rows,calendar_free_verified=True,shared_wallet_verified=True,no_artificial_cap_verified=True)
    assert qualify(doc)["historical_pass"] and not qualify(doc)["live_pass"]
    rows[0]["balance"]=999999;assert not qualify(doc)["historical_pass"];rows[0]["balance"]=1_000_000
    rows[0]["mc"]=60;assert not qualify(doc)["historical_pass"];rows[0]["mc"]=55
    rows[0]["config_sha256"]="b"*64;assert not qualify(doc)["historical_pass"];rows[0]["config_sha256"]=h
    rows.pop();assert not qualify(doc)["historical_pass"]
    print("CP194 qualification self-test passed (synthetic fixture, not historical replay)")
if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1]=="--selftest": selftest()
    else:
        result=qualify(json.load(open(sys.argv[1])))
        print(json.dumps(result,indent=2))
        sys.exit(0 if result["historical_pass"] else 1)
