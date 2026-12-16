#!/usr/bin/env python3
"""Sequential native full-history runner for the F3-only F4U candidate.

Layout: ROOT/windows/{2012,...,2026,continuous}/plan.json, original.csv,
inputs/..., baseline/{1,2}/receipt.json.gz and baseline/{1,2}/accepted.json.
Plans are recovered CP220F4C_PLAN_V1 contracts with exact original F3 book hash
and archived balances. Missing inputs are reported, never replaced by guesses.
The output directory is immutable by identity; reuse accepted arms only.
"""
import argparse,gzip,hashlib,json,os,subprocess
from pathlib import Path
from verify_f4u_matrix import check_receipt,FIELDS,EXPECTED,sha
def read(p):return json.loads(p.read_text())
def save(p,x):
    t=p.with_suffix(".tmp");t.write_text(json.dumps(x,indent=2)+"\n");t.replace(p)
def raw(p):
    with gzip.open(p,"rt") as f:return json.load(f)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("root","runtime","baseline","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--runtime-sha256",required=True);p.add_argument("--windows",nargs="*",default=[str(y) for y in range(2012,2027)]+["continuous"])
    a=p.parse_args();root=a.root.resolve();rt=a.runtime.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    dll=sha(rt/"NovemberReplay.dll");assert dll==a.runtime_sha256
    subprocess.run(["sha256sum","--quiet","-c","SHA256SUMS"],cwd=rt,check=True)
    b=read(a.baseline);bench={(r["scope"],r["start"],r["cost"]):r for r in b["rows"]};assert set(bench)==EXPECTED
    cfg={"runtime_sha256":dll,"candidate_flag":"RESEARCH_CP220F4U_PRESERVE_GROWTH","baseline_sha256":sha(a.baseline)}
    lock=out/"contract.json"
    if lock.exists():assert read(lock)==cfg
    else:save(lock,cfg)
    state=[]
    for name in a.windows:
        assert name=="continuous" or name in {str(y) for y in range(2012,2027)}
        year=2012 if name=="continuous" else int(name);scope="CONTINUOUS" if name=="continuous" else "ROLLING";end=2026 if scope=="CONTINUOUS" else min(year+4,2026)
        w=root/"windows"/name;plan=w/"plan.json";book=w/"original.csv";inp=w/"inputs"
        try:
            spec=read(plan);c=next(x for x in spec["cohorts"] if x["id"]==spec["primary_id"])
            assert c["capital"]==100 and c["birth_utc"][:10]==f"{year}-01-01" and c["end_year"]==end
            assert sha(book)==spec["original_book_sha256"]
            for f,h in spec["locked_files"].items():assert sha(inp/f)==h,f
        except (OSError,KeyError,ValueError,AssertionError,StopIteration) as e:
            state.append({"window":name,"status":"MISSING_OR_INVALID_INPUTS","reason":str(e)});save(out/"progress.json",state);continue
        for cost in (1,2):
            try:
                oldp=w/"baseline"/str(cost)/"receipt.json.gz";oldmeta=read(oldp.parent/"accepted.json")
                assert sha(oldp)==oldmeta["receipt_sha256"]
                old=raw(oldp);bm=check_receipt(old,cost,c["cutoff_utc"]);assert bm["balance"]==bench[(scope,year,cost)]["balance"]==spec["expected_f3_balance"][str(cost)]
                profile=c["profiles"]["I"];pid=c["profile_ids"]["I"]
                for active in (False,True):
                    d=out/name/("ACTIVE" if active else "CONTROL")/str(cost);d.mkdir(parents=True,exist_ok=True);ap=d/"accepted.json";rp=d/f"{pid}_B_cost{cost}.json.gz"
                    identity={"scope":scope,"start":year,"end":end,"cost":cost,"active":active,"runtime_sha256":dll,"plan_sha256":sha(plan),"book_sha256":sha(book),"baseline_receipt_sha256":sha(oldp)}
                    if ap.exists():
                        accepted=read(ap);assert accepted["identity"]==identity and sha(rp)==accepted["receipt_sha256"]
                    else:
                        assert not rp.exists(),"unaccepted receipt: quarantine before retry"
                        env={k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL","DOTNET_ROOT") if k in os.environ}
                        env.update({k:str(inp/v[4:]) if v.startswith("dir:") else str(inp/v[5:]) if v.startswith("file:") else v for k,v in {**c["common_env"],**profile["env"]}.items()})
                        env.update(DOTNET_GCHeapHardLimit="0xA0000000",DOTNET_gcServer="0",DOTNET_PROCESSOR_COUNT="1",BTC_INPUT=str(inp/c["inputs"]["btc"]),MACRO_DATA=str(inp/c["inputs"]["macro"]),SEED_DATA=str(inp/c["inputs"]["seed_dir"]),RESEARCH_CONFIGS=str(inp/profile["file"]),RESEARCH_COST=str(cost),RESEARCH_PATH="B",RESEARCH_CP220F_GROWTH="1",RESEARCH_CP220F_MATCH_ALL="1",CP201_SHADOW_FILE=str(book),CP220F_SHADOW_SHA256=sha(book),RESEARCH_CP220F4U_PRESERVE_GROWTH=str(int(active)))
                        with (d/"native.log").open("w") as f:subprocess.run([str(rt/"NovemberReplay"),str(inp/c["inputs"]["xau"]),str(inp/c["inputs"]["eur"]),str(d/"out.json"),"annual",str(year),str(end)],env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
                        r=raw(rp);m=check_receipt(r,cost,c["cutoff_utc"])
                        assert r["CP220F"]["PreserveGrowth"] is active and r["CP220F"]["Hash"]==sha(book)
                        assert r["Summary"]["cfg"]["Name"]==pid+"_B"
                        if not active:assert m==bm and all(r[k]==old[k] for k in FIELDS) and r["CP220F"]["Switches"]==old["CP220F"]["Switches"],"disabled parity failure"
                        accepted={"identity":identity,**m,"receipt_sha256":sha(rp),"baseline":bm["balance"],"switches":len(r["CP220F"]["Switches"]),"blocks":r["CP220F"]["PreservationBlocks"]};save(ap,accepted)
                    state.append({"window":name,"status":"ACCEPTED_TERMINAL",**accepted});save(out/"progress.json",state)
            except (OSError,KeyError,ValueError,AssertionError,subprocess.CalledProcessError) as e:
                state.append({"window":name,"cost":cost,"status":"BLOCKED","reason":str(e)});save(out/"progress.json",state)
    print("Progress:",out/"progress.json")
    # Final promotion is performed only by verify_f4u_matrix.py on all 32
    # active raw receipts and their matched disabled controls.
if __name__=="__main__":main()
