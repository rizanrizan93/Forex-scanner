#!/usr/bin/env python3
"""Build causal F4A mode-specific and F4B cohort evidence from actual native receipts.
No equity scaling, interpolation, terminal carry-forward, or future-timestamp marks.
A malformed/missing required arm invalidates the whole book, not just losing cohorts.
Manifest schema documented in CP220F4C_HANDOFF. Run --selftest for synthetic fixtures only.
"""
import argparse,bisect,csv,datetime as dt,gzip,hashlib,json,math,tempfile
from pathlib import Path
UTC=dt.timezone.utc
DAY=dt.timedelta(days=1)
HOUR=dt.timedelta(hours=1)
MODES=("I","X","M")
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()
def timestamp(s):
    x=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    if x.tzinfo is None: # native DateTime may serialize without suffix; declared UTC
        x=x.replace(tzinfo=UTC)
    if x.utcoffset()!=dt.timedelta(0): raise ValueError("timestamp not UTC")
    return x.astimezone(UTC)
def fmt(x): return x.isoformat().replace("+00:00","Z")
def require(ok,msg):
    if not ok: raise ValueError(msg)
def finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def marks(r,birth,initial,cost,expected_cutoff):
    s=r["Summary"]; cutoff=timestamp(s["ActualCutoff"])
    require(cutoff==expected_cutoff and cutoff>birth,"cutoff mismatch")
    require(s["cfg"]["Cost"]==cost and s["cfg"]["Leverage"]==200 and s["cfg"]["Adverse"] is False,"path/cost/leverage")
    require(s["TotalContributions"]==initial and not r["CashFlows"],"unexpected cash contribution")
    require(s["OpenPositions"]==s["TerminalForcedCloses"]==s["ErrorCount"]==0 and not s["AccountingBlock"] and not s["Quarantined"],"invalid terminal")
    require(not r["Open"] and not r["Errors"],"invalid open/error ledger")
    require(not r.get("CP220F",{}).get("Enabled",False) and not r.get("PortfolioSelectorAudit",{}).get("Enabled",False),"adaptive reference")
    require(finite(s["EndingBalance"]) and s["EndingBalance"]>0,"nonpositive terminal")
    pnl=sum(t["Pnl"] for t in r["Ledger"])
    order_pnl=sum(t["NetProfit"] for t in r["OrderLedger"])
    tol=max(1e-6,abs(s["EndingBalance"])*1e-10)
    require(abs(initial+pnl-s["EndingBalance"])<=tol and abs(initial+order_pnl-s["EndingBalance"])<=tol,"ledger reconciliation")
    cash=[(timestamp(x["At"]),x["Balance"]) for x in r["CashLedger"]]
    eq=[(timestamp(x["At"]),x["Equity"]) for x in r["EquityCurve"]]
    for seq in (cash,eq):
        require(all(birth<=t<=cutoff and finite(v) for t,v in seq),"invalid mark")
        require(all(a[0]<=b[0] for a,b in zip(seq,seq[1:])),"mark order")
    entries=[]; closes=[]
    for x in r["OrderLedger"]:
        a,b=timestamp(x["EntryTime"]),timestamp(x["ClosingTime"])
        require(birth<=a<=b<=cutoff,"order date")
        entries.append(a);closes.append(b)
    entries.sort();closes.sort()
    ct=[t for t,_ in cash]; et=[t for t,_ in eq]
    events=sorted(entries+closes+ct)
    out={}; rejected={"open_no_fresh_equity":0,"nonpositive":0}
    at=birth+DAY
    while at<=cutoff:
        # All observations strictly BEFORE the evaluation boundary.
        opened=bisect.bisect_left(entries,at)-bisect.bisect_left(closes,at)
        require(opened>=0,"position count")
        if opened==0:
            i=bisect.bisect_left(ct,at)-1
            v=cash[i][1] if i>=0 else initial
        else:
            j=bisect.bisect_left(et,at)-1
            last=bisect.bisect_left(events,at)-1
            if j<0 or at-et[j]>HOUR or (last>=0 and events[last]>=et[j]):
                rejected["open_no_fresh_equity"]+=1;at+=DAY;continue
            v=eq[j][1]
        if not finite(v) or v<=0: rejected["nonpositive"]+=1
        else: out[at]=v
        at+=DAY
    return out,rejected
def read_arm(base,arm,birth,initial,cost,cutoff,expected_id):
    p=base/arm["receipt"]
    require(sha(p)==arm["receipt_sha256"],"receipt hash mismatch")
    with gzip.open(p,"rt") as f:r=json.load(f)
    require(r["Summary"]["cfg"]["Name"]==expected_id+"_B","native profile ID mismatch")
    return marks(r,birth,initial,cost,cutoff)
def build(manifest,out,cohort_out,primary_override=None):
    m=json.loads(manifest.read_text());base=manifest.parent
    require(m["schema"]=="CP220F4C_NATIVE_COHORT_V1","manifest schema")
    require(m.get("provenance")=="ACTUAL_NATIVE_REPLAY","native receipts required")
    require(m.get("plan_sha256") and sha(base/m["plan"])==m["plan_sha256"],"predeclared plan hash")
    plan=json.loads((base/m["plan"]).read_text())
    require(plan["schema"]=="CP220F4C_PLAN_V1","plan schema")
    specs={x["id"]:x for x in plan["cohorts"]}
    require(len(specs)==len(plan["cohorts"]),"duplicate planned cohort")
    records={x["id"]:x for x in m["cohorts"]}
    require(len(records)==len(m["cohorts"]) and records.keys()==specs.keys(),"all planned cohorts required")
    primary=primary_override or plan["primary_id"]; require(primary in specs,"primary cohort")
    primary_rows=[];cohort_rows=[];audit={}
    for cid in sorted(records):
        x=records[cid]; spec=specs[cid]; birth=timestamp(spec["birth_utc"]);initial=spec["capital"];cutoff=timestamp(spec["cutoff_utc"])
        require(birth==dt.datetime(birth.year,1,1,tzinfo=UTC),"year-start cohort only")
        require(finite(initial) and initial>0,"capital")
        require(set(x["arms"])==set(MODES),"three modes required")
        counts={}
        for mode in MODES:
            pair=x["arms"][mode];require(set(pair)=={"1","2"},"paired cost required")
            expected_id=spec["profile_ids"][mode]
            n,nrej=read_arm(base,pair["1"],birth,initial,1,cutoff,expected_id)
            s,srej=read_arm(base,pair["2"],birth,initial,2,cutoff,expected_id)
            # Intersect paired costs of ONE mode, not six streams across all donors.
            dates=sorted(n.keys()&s.keys());require(dates,"empty native paired mode evidence")
            counts[mode]={"normal":len(n),"stress":len(s),"paired":len(dates),"rejected_normal":nrej,"rejected_stress":srej}
            for at in dates:
                cohort_rows.append([cid,fmt(birth),fmt(at),mode,"FRESH",repr(n[at]),repr(s[at])])
                if cid==primary: primary_rows.append([fmt(at),mode,"FRESH",repr(n[at]),repr(s[at])])
        audit[cid]=counts
    for p,header,rows in [(out,["at","mode","quality","normal","stress"],primary_rows),(cohort_out,["cohort","birth_utc","mark_utc","mode","quality","normal","stress"],cohort_rows)]:
        with p.open("x",newline="") as f:
            w=csv.writer(f,lineterminator="\n");w.writerow(header);w.writerows(rows)
    return {"pairwise_book_sha256":sha(out),"cohort_book_sha256":sha(cohort_out),"counts":audit}
def selftest():
    birth=dt.datetime(2023,1,1,tzinfo=UTC);cutoff=birth+4*DAY
    r={"Summary":{"cfg":{"Cost":1,"Leverage":200,"Adverse":False},"ActualCutoff":fmt(cutoff),"TotalContributions":500,"OpenPositions":0,"TerminalForcedCloses":0,"ErrorCount":0,"AccountingBlock":False,"Quarantined":False,"EndingBalance":510},"CashFlows":[],"Open":[],"Errors":[],"Ledger":[{"Pnl":10}],"OrderLedger":[{"EntryTime":fmt(birth+DAY+HOUR),"ClosingTime":fmt(birth+3*DAY),"NetProfit":10}],"CashLedger":[{"At":fmt(birth+3*DAY),"Balance":510}],"EquityCurve":[{"At":fmt(birth+2*DAY-dt.timedelta(minutes=30)),"Equity":495}]}
    a,reject=marks(r,birth,500,1,cutoff)
    assert a[birth+DAY]==500
    assert a[birth+2*DAY]==495
    assert birth+3*DAY not in a # exact-boundary close is NOT yet known; stale mark
    assert a[birth+4*DAY]==510
    assert reject["open_no_fresh_equity"]==1
    r["CashLedger"].append({"At":fmt(cutoff),"Balance":1e99})
    assert marks(r,birth,500,1,cutoff)[0]==a # exact-cutoff perturbation
    r["Summary"]["TotalContributions"]=100
    try: marks(r,birth,500,1,cutoff)
    except ValueError: pass
    else: raise AssertionError("cash contribution mismatch")
    print("F4C_BOOK PASS 7 fixtures (synthetic provenance/mark tests only)")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--selftest",action="store_true");p.add_argument("--manifest",type=Path);p.add_argument("--pairwise",type=Path);p.add_argument("--cohort",type=Path);p.add_argument("--primary");a=p.parse_args()
    if a.selftest:selftest()
    else:
        if not all((a.manifest,a.pairwise,a.cohort)):p.error("manifest, pairwise and cohort required")
        print(json.dumps(build(a.manifest,a.pairwise,a.cohort,a.primary),indent=2))
