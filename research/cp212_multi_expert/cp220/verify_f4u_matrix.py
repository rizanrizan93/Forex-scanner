#!/usr/bin/env python3
"""Mandatory matrix collector. Verifies raw receipts, not merely a claimed result.
Input manifest maps each arm to exact candidate/control receipt, archived F3
receipt, plan, book, and runtime DLL. Paths relative to --root. Missing arms
remain pending. Exit 2 unless the full matrix passes historical gates.
"""
import argparse,csv,gzip,hashlib,json,math
from pathlib import Path

FIELDS=("Ledger","OrderLedger","CashLedger","EquityCurve","Monthly","Annual","CashFlows")
EXPECTED={("ROLLING",y,c) for y in range(2012,2027) for c in (1,2)}|{("CONTINUOUS",2012,c) for c in (1,2)}
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(p.read_text())
def raw(p): 
    with gzip.open(p,"rt") as f:return json.load(f)
def check_receipt(r,cost,cutoff):
    s=r["Summary"];cfg=s["cfg"]
    assert s["TotalContributions"]==100 and not r["CashFlows"],"cash identity"
    assert cfg["Cost"]==cost and cfg["Leverage"]==200 and not cfg["Adverse"],"cost/leverage identity"
    assert s["ActualCutoff"]==cutoff,"cutoff identity"
    assert s["OpenPositions"]==s["ErrorCount"]==s["TerminalForcedCloses"]==0 and not s["AccountingBlock"] and not s["Quarantined"],"terminal error"
    b=s["EndingBalance"];dd=s["MaxEquityDDPct"];margin=s["MaxObservedMarginPct"]
    assert all(math.isfinite(x) for x in (b,dd,margin)) and b>=0 and dd>=0 and margin>=0,"invalid financials"
    a=abs(100+sum(t["Pnl"] for t in r["Ledger"])-b);o=abs(100+sum(t["NetProfit"] for t in r["OrderLedger"])-b)
    assert max(a,o)<=max(1e-6,abs(b)*1e-10),"ledger reconciliation"
    return dict(balance=b,dd=dd,margin=margin,baskets=s["Baskets"],ledger_residual=a,order_residual=o)
def evaluate(root,baseline,manifest):
    base={(x["scope"],x["start"],x["cost"]):x for x in baseline["rows"]}
    assert set(base)==EXPECTED and len(baseline["rows"])==32
    assert manifest["candidate"] and manifest["runtime_sha256"] and manifest["candidate_flag"]=="RESEARCH_CP220F4U_PRESERVE_GROWTH"
    assert sha(root/manifest["runtime_dll"])==manifest["runtime_sha256"]
    arms={}
    for x in manifest["arms"]:
        key=(x["scope"],x["start"],x["cost"])
        assert key in EXPECTED and key not in arms,"extra or duplicate arm"
        arms[key]=x
    results=[]
    for k in sorted(EXPECTED):
        b=base[k];x=arms.get(k);row={"scope":k[0],"start":k[1],"end":b["end"],"cost":k[2],"full_five_years":b["full_five_years"],"F3":b["balance"],"status":"PENDING"}
        if x:
            try:
                for name in ("plan","book","baseline_receipt","control_receipt","candidate_receipt"):
                    assert sha(root/x[name])==x[name+"_sha256"],name+" hash"
                plan=read(root/x["plan"]);cohort=next(q for q in plan["cohorts"] if q["id"]==plan["primary_id"])
                assert cohort["capital"]==100 and cohort["birth_utc"][:4]==str(k[1]) and cohort["end_year"]==b["end"]
                assert plan["original_book_sha256"]==x["book_sha256"],"not original book"
                assert plan["expected_f3_balance"][str(k[2])]==b["balance"],"baseline endpoint lock"
                for name,h in plan["locked_files"].items():assert sha(root/x["input_dir"]/name)==h,"locked input "+name
                old=raw(root/x["baseline_receipt"]);control=raw(root/x["control_receipt"]);new=raw(root/x["candidate_receipt"])
                m0=check_receipt(old,k[2],cohort["cutoff_utc"]);m1=check_receipt(control,k[2],cohort["cutoff_utc"]);m2=check_receipt(new,k[2],cohort["cutoff_utc"])
                assert m0["balance"]==b["balance"] and m1==m0 and all(control[f]==old[f] for f in FIELDS) and control["CP220F"]["Switches"]==old["CP220F"]["Switches"],"disabled parity"
                assert control["CP220F"]["PreserveGrowth"] is False and new["CP220F"]["PreserveGrowth"] is True,"candidate flag"
                assert new["CP220F"]["Hash"]==x["book_sha256"] and control["CP220F"]["Hash"]==x["book_sha256"],"receipt book identity"
                assert new["Summary"]["cfg"]["Name"]==control["Summary"]["cfg"]["Name"]==cohort["profile_ids"]["I"]+"_B","profile identity"
                row.update(m2,candidate_receipt_sha256=x["candidate_receipt_sha256"],delta_pct=(m2["balance"]/b["balance"]-1)*100,nonregression=m2["balance"]>=b["balance"]-max(1e-8,abs(b["balance"])*1e-12),risk_pass=m2["dd"]<60 and m2["margin"]<=50,status="VERIFIED")
            except (AssertionError,KeyError,OSError,ValueError,StopIteration) as exc:row.update(status="BLOCKED",reason=str(exc))
        results.append(row)
    n=sum(x["status"]=="VERIFIED" for x in results);passed=n==32 and all(x.get("nonregression") and x.get("risk_pass") for x in results)
    return {"candidate":manifest["candidate"],"runtime_sha256":manifest["runtime_sha256"],"expected":32,"verified":n,"promotion":"HISTORICAL_GATE_PASS_ONLY" if passed else "BLOCKED","live_qualified":False,"rows":results}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",type=Path,required=True);p.add_argument("--baseline",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=evaluate(a.root,read(a.baseline),read(a.manifest));a.out.write_text(json.dumps(r,indent=2)+"\n")
    with a.out.with_suffix(".csv").open("w",newline="") as f:
        keys=list(dict.fromkeys(k for row in r["rows"] for k in row));w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(r["rows"])
    print(f'{r["verified"]}/32 verified; {r["promotion"]}')
    return 0 if r["promotion"]=="HISTORICAL_GATE_PASS_ONLY" else 2
if __name__=="__main__":raise SystemExit(main())
