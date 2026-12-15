#!/usr/bin/env python3
"""Execute the first 2023 F4 historical financial ablation after verified cohort evidence.
Requires the ORIGINAL F3 2023 book and an accepted locked 36-arm cohort manifest.
Never substitute synthetic data. Uses actual $100 shared wallet; cohort capitals are evidence only.
2024 and wider rolling matrix follow only after the first controls pass.
"""
import argparse,csv,gzip,json,os,subprocess,sys
from pathlib import Path
from build_f4_cohort_book import sha,require,build
ORIGINAL_BOOK="33be9c3269744468e12d6e73ae285f5b5a740246c97144c368e2ae14732e0787"
F3_EXPECTED={1:509.4677691002404,2:259.0889991937653}
def atomic(p,obj):
 tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(obj,indent=2)+"\n");tmp.replace(p)
def main(plan_path,manifest,original_book,runtime,out):
 root=plan_path.parent.resolve();plan=json.loads(plan_path.read_text());m=json.loads(manifest.read_text())
 require(plan["schema"]=="CP220F4C_PLAN_V1" and m["schema"]=="CP220F4C_NATIVE_COHORT_V1","schemas")
 require(m["plan_sha256"]==sha(plan_path),"plan/manifest mismatch")
 require(sha(original_book)==ORIGINAL_BOOK,"original F3 2023 shadow book hash mismatch")
 require(sha(runtime/"NovemberReplay.dll")==plan["runtime_dll_sha256"],"runtime DLL")
 subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=runtime,check=True,stdout=subprocess.DEVNULL)
 for p,h in plan["locked_files"].items():
  f=(root/p).resolve();require(f.is_relative_to(root) and f.is_file() and sha(f)==h,"locked input "+p)
 out.mkdir(parents=True,exist_ok=True);out=out.resolve()
 pair=out/"pairwise.csv";cohort=out/"cohort.csv";bookaudit=out/"book_audit.json"
 if bookaudit.exists():
  audit=json.loads(bookaudit.read_text());require(audit["manifest_sha256"]==sha(manifest) and audit["pairwise_book_sha256"]==sha(pair) and audit["cohort_book_sha256"]==sha(cohort),"resume book identity")
 else:
  audit=build(manifest,pair,cohort,"Y2023_C100");audit["manifest_sha256"]=sha(manifest);atomic(bookaudit,audit)
 c=next(x for x in plan["cohorts"] if x["id"]=="Y2023_C100")
 require(c["capital"]==100 and c["birth_utc"]=="2023-01-01T00:00:00Z","main wallet identity")
 p=c["profiles"]["I"];inp=c["inputs"];expected_id=c["profile_ids"]["I"]
 # Same actual input and profile in every comparison; flags changed one factor at a time.
 variants=[
  ("F3_CONTROL",original_book,False,False),
  ("EXPANDED_BOOK_CONTROL",pair,False,False),
  ("A_ORIGINAL",original_book,True,False),
  ("A_EXPANDED",pair,True,False),
  ("B_ORIGINAL",original_book,False,True),
  ("AB_EXPANDED",pair,True,True)]
 rows=[]
 for name,book,use_a,use_b in variants:
  for cost in (1,2):
   dest=out/name/str(cost);dest.mkdir(parents=True,exist_ok=True)
   receipt=dest/f"{expected_id}_B_cost{cost}.json.gz";done=dest/"accepted.json"
   identity={"plan_sha256":sha(plan_path),"manifest_sha256":sha(manifest),"book_sha256":sha(book),"cohort_sha256":sha(cohort) if use_b else None,"runtime_dll_sha256":plan["runtime_dll_sha256"],"variant":name,"cost":cost}
   if done.exists():
    row=json.loads(done.read_text());require(row["identity"]==identity and row["receipt_sha256"]==sha(receipt),"resume mismatch")
   else:
    require(not receipt.exists(),"unaccepted receipt exists; quarantine before retry")
    env={k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL","DOTNET_ROOT","DOTNET_GCHeapHardLimit") if k in os.environ}
    for k,v in {**c["common_env"],**p["env"]}.items():
     env[k]=str(root/v[4:]) if v.startswith("dir:") else str(root/v[5:]) if v.startswith("file:") else v
    env.update(BTC_INPUT=str(root/inp["btc"]),MACRO_DATA=str(root/inp["macro"]),SEED_DATA=str(root/inp["seed_dir"]),RESEARCH_CONFIGS=str(root/p["file"]),RESEARCH_COST=str(cost),RESEARCH_PATH="B",RESEARCH_CP220F_GROWTH="1",RESEARCH_CP220F_MATCH_ALL="1",CP201_SHADOW_FILE=str(book.resolve()),CP220F_SHADOW_SHA256=sha(book))
    if use_a:env["RESEARCH_CP220F4_PAIRWISE"]="1"
    if use_b:env.update(RESEARCH_CP220F4_COHORT="1",CP220F4_COHORT_FILE=str(cohort),CP220F4_COHORT_SHA256=sha(cohort))
    cmd=[str(runtime/"NovemberReplay"),str(root/inp["xau"]),str(root/inp["eur"]),str(dest/"out.json"),"annual","2023","2026"]
    with (dest/"native.log").open("x") as f:subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
    with gzip.open(receipt,"rt") as f:r=json.load(f)
    s=r["Summary"];a=r["CP220F"]
    require(s["TotalContributions"]==100 and not r["CashFlows"],"actual wallet changed")
    require(s["ActualCutoff"].replace("+00:00","Z") in ("2026-10-09T20:59:00Z","2026-10-09T20:59:00"),"cutoff")
    require(s["OpenPositions"]==s["ErrorCount"]==s["TerminalForcedCloses"]==0 and not s["AccountingBlock"] and not s["Quarantined"],"terminal integrity")
    require(a["Enabled"] and a["PairwiseEnabled"]==use_a and a["CohortEnabled"]==use_b,"selector flag identity")
    residual=abs(100+sum(t["Pnl"] for t in r["Ledger"])-s["EndingBalance"])
    require(residual<=max(1e-6,abs(s["EndingBalance"])*1e-10),"ledger residual")
    if name=="F3_CONTROL":require(abs(s["EndingBalance"]-F3_EXPECTED[cost])<=1e-6,"F3 endpoint parity failed, stop all challengers")
    row={"identity":identity,"receipt_sha256":sha(receipt),"balance":s["EndingBalance"],"dd":s["MaxEquityDDPct"],"margin":s["MaxObservedMarginPct"],"baskets":s["Baskets"],"ledger_residual":residual,"selector":a,"scope":"historical 2023 partial window; no live qualification"}
    atomic(done,row)
   rows.append(row)
   atomic(out/"progress.json",{"completed":len(rows),"planned":12,"rows":rows})
 atomic(out/"terminal.json",{"status":"2023_ABLATION_COMPLETE","rows":rows,"limitations":["endpoint baseline parity only unless original full receipts separately compared","partial window through 2026-10-09","MC deferred research only","no production qualification"]})
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for k in ("plan","manifest","original-book","runtime","out"):p.add_argument("--"+k,type=Path,required=True)
 a=p.parse_args();main(a.plan.resolve(),a.manifest.resolve(),a.original_book.resolve(),a.runtime.resolve(),a.out.resolve())
