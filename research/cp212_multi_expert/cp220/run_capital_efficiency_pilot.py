#!/usr/bin/env python3
"""Reproduce isolated F4P/F4Q/F4R native $100 Growth-All paired pilot.
Requires recovered original input root and accepted standalone G reference.
No calendar-driven strategy logic; year identifies only a replay window.
"""
import argparse,gzip,hashlib,json,os,subprocess,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
DLLS={
 "F4P":"7a84f4317e23f260a9c897185f5b45eec57965a301d780f631955264a0880dfe",
 "F4Q":"617bc1017899ec93302995ed65bf1af93151ae9b1861219d47514c9bc72c7b2d",
 "F4R":"68e994bf9d42e2cb76b6c78b3aaae136a1e974d8e383600b6947a3b285bc398c"
}
FLAGS={"F4P":"RESEARCH_CP220F4_BTC_GRID_FIX","F4Q":"RESEARCH_CP220F4_MATURED_BUDGET","F4R":"RESEARCH_CP220F4_INDEPENDENT_MARGIN"}
RECEIPT_FLAGS={"F4P":"GridFix","F4Q":"MaturedBudgetEnabled","F4R":"IndependentMarginEnabled"}
def sha(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def load(p):return json.loads(p.read_text())
def save(p,obj):
 t=p.with_suffix(".tmp");t.write_text(json.dumps(obj,indent=2)+"\n");t.replace(p)
def run(root,engine,year,cost,active):
 runtime=root/engine.lower()/"runtime";dll=DLLS[engine];assert sha(runtime/"NovemberReplay.dll")==dll
 plan_path=root/("native/plan.json" if year==2024 else "priority/2025/native/plan.json");plan=load(plan_path);spec=next(c for c in plan["cohorts"] if c["id"]==f"Y{year}_C100");inputs=root/("pilot" if year==2024 else "prepared/2025")
 for k,v in plan["locked_files"].items():assert sha(inputs/k)==v,(k,"input mismatch")
 base=root/f"growth_all_{year}";profile=base/"profile.json";p=load(profile)[0];m=load(inputs/spec["profiles"]["M"]["file"])[0];assert p==dict(m,Id=p["Id"],EarlyMask=7,EarlyThreshold=1e100)
 bdir=base/str(cost);a=load(bdir/"accepted.json");bp=next(bdir.glob("*.json.gz"));assert sha(bp)==a["receipt_sha256"] and sha(profile)==a["profile_sha256"];br=json.load(gzip.open(bp,"rt"))
 result=root/f"{engine.lower()}_repro"/str(year);dest=result/("ACTIVE" if active else "CONTROL")/str(cost);dest.mkdir(parents=True,exist_ok=True);receipt=dest/bp.name;ap=dest/"accepted.json"
 identity={"year":year,"cost":cost,"engine":engine,"active":active,"runtime_sha256":dll,"plan_sha256":sha(plan_path),"profile_sha256":sha(profile),"baseline_receipt_sha256":sha(bp)}
 if ap.exists():
  row=load(ap);assert row["identity"]==identity and sha(receipt)==row["receipt_sha256"];return row
 if active:
  for c in (1,2):
   d=result/"CONTROL"/str(c);z=load(d/"accepted.json");assert z["identity"]["runtime_sha256"]==dll and not z["identity"]["active"] and all(z["parity"].values()) and sha(next(d.glob("*.json.gz")))==z["receipt_sha256"]
 assert not receipt.exists(),"unaccepted receipt"
 env={k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL","DOTNET_ROOT") if k in os.environ}
 env.update(DOTNET_GCHeapHardLimit="0x65000000",DOTNET_gcServer="0",DOTNET_PROCESSOR_COUNT="1")
 env.update({k:str(inputs/v[4:]) if v.startswith("dir:") else str(inputs/v[5:]) if v.startswith("file:") else v for k,v in spec["common_env"].items()})
 assert env["RESEARCH_ENTRY_MARGIN"]=="0.40"
 env.update(BTC_INPUT=str(inputs/spec["inputs"]["btc"]),MACRO_DATA=str(inputs/spec["inputs"]["macro"]),SEED_DATA=str(inputs/spec["inputs"]["seed_dir"]),RESEARCH_CONFIGS=str(profile),RESEARCH_COST=str(cost),RESEARCH_PATH="B",CP220F4_REFERENCE_ONLY="1",CP220F4_SHADOW_CAPITAL="100",RESEARCH_CP220F4_OPPORTUNITY_AUDIT="1")
 for name,key in FLAGS.items():env[key]=str(int(active and name==engine))
 with (dest/"native.log").open("w") as log:subprocess.run([str(runtime/"NovemberReplay"),str(inputs/spec["inputs"]["xau"]),str(inputs/spec["inputs"]["eur"]),str(dest/"out.json"),"annual",str(year),str(spec["end_year"])],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
 with gzip.open(receipt,"rt") as f:r=json.load(f)
 s=r["Summary"];op=r["OpportunityAudit"];assert op["Enabled"]
 for name,key in RECEIPT_FLAGS.items():assert op.get(key,False)==(active and name==engine)
 assert s["cfg"]["Name"]==p["Id"]+"_B" and s["cfg"]["Cost"]==cost and s["cfg"]["Leverage"]==200 and not s["cfg"]["Adverse"] and s["TotalContributions"]==100 and not r["CashFlows"] and s["ActualCutoff"]==spec["cutoff_utc"]
 assert not r["CP220F"]["Enabled"] and s["OpenPositions"]==s["ErrorCount"]==s["TerminalForcedCloses"]==0 and not s["AccountingBlock"] and not s["Quarantined"] and not r["Open"] and not r["Errors"]
 balance=s["EndingBalance"];res=abs(100+sum(t["Pnl"] for t in r["Ledger"])-balance);ores=abs(100+sum(t["NetProfit"] for t in r["OrderLedger"])-balance);assert max(res,ores)<=max(1e-6,abs(balance)*1e-10)
 parity={k:r[k]==br[k] for k in ("Ledger","OrderLedger","CashLedger","EquityCurve","Monthly","Annual","CashFlows")};parity.update(EndingBalance=balance==a["balance"],DD=s["MaxEquityDDPct"]==a["dd"],Margin=s["MaxObservedMarginPct"]==a["margin"])
 if not active:assert all(parity.values()),parity
 row={"identity":identity,"receipt_sha256":sha(receipt),"balance":balance,"baseline":a["balance"],"delta_pct":(balance/a["balance"]-1)*100,"dd":s["MaxEquityDDPct"],"margin":s["MaxObservedMarginPct"],"baskets":s["Baskets"],"PF":s["PF"],"grid_repairs":op["GridRepairs"],"counts":op["Counts"],"samples":len(op["Samples"]),"parity":parity,"ledger_residual":res,"order_residual":ores};save(ap,row);print(json.dumps(row),flush=True);return row

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",type=Path,required=True);p.add_argument("--engine",choices=DLLS,required=True);p.add_argument("--year",type=int,choices=[2024,2025],default=2025);p.add_argument("--active",action="store_true");p.add_argument("--jobs",type=int,choices=[1,2],default=2);a=p.parse_args();root=a.root.resolve()
 subprocess.run(["sha256sum","--quiet","-c","SHA256SUMS"],cwd=root/a.engine.lower()/"runtime",check=True)
 with ThreadPoolExecutor(a.jobs) as pool:list(pool.map(lambda c:run(root,a.engine,a.year,c,a.active),[1,2]))
