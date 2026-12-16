#!/usr/bin/env python3
"""Run predeclared isolated native donor cohorts; resumable, hash-locked.
The plan MUST be prepared from the exact recovered F3 reference profiles and inputs.
No fabricated input data, no adaptive selector, no capital change to main wallet.
This runner does not recover market data or certify original donor parity by itself.
"""
import argparse,gzip,json,math,os,subprocess
from concurrent.futures import ThreadPoolExecutor

from native_replay_process import run_native
from pathlib import Path
from build_f4_cohort_book import sha,require,timestamp,marks,MODES
def load(p): return json.loads(p.read_text())
def atomic(p,obj):
    tmp=p.with_suffix(p.suffix+".tmp");tmp.write_text(json.dumps(obj,indent=2)+"\n");tmp.replace(p)
def main(plan_path,out,runtime,jobs=1):
    plan=load(plan_path);digest=sha(plan_path);root=plan_path.parent.resolve()
    require(plan["schema"]=="CP220F4C_PLAN_V1","plan schema")
    require(plan["provenance"]=="ACTUAL_NATIVE_REPLAY","actual native provenance required")
    require(plan["runtime_dll_sha256"]==sha(runtime/"NovemberReplay.dll"),"runtime mismatch")
    subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=runtime,check=True,stdout=subprocess.DEVNULL)
    locked=plan["locked_files"]
    def lock_path(v):
        p=(root/v).resolve()
        require(p.is_relative_to(root),"locked input outside root")
        return p
    def locked_file(v):
        require(v in locked,"input not locked: "+v)
        return lock_path(v)
    for v,h in locked.items():
        p=lock_path(v);require(p.is_file() and sha(p)==h,"input hash mismatch: "+v)
    def locked_dir(v):
        p=lock_path(v);require(p.is_dir(),"input dir missing")
        files={x.resolve() for x in p.rglob("*") if x.is_file()}
        require(files and files.issubset({lock_path(k) for k in locked}),"unlocked directory member")
        return p
    out.mkdir(parents=True,exist_ok=True);out=out.resolve()
    manifest_path=out/"native_manifest.json"
    # Store plan by reference, not copying its locked price inputs into git.
    saved_plan=out/"plan.json"
    if saved_plan.exists():require(sha(saved_plan)==digest,"resume plan mismatch")
    else:saved_plan.write_bytes(plan_path.read_bytes())
    def run(c,cid,birth,cutoff,year,capital,xau,eur,btc,macro,seed,mode,config,p,expected,cost):
        dest=out/cid/mode/str(cost);dest.mkdir(parents=True,exist_ok=True)
        receipt=dest/f"{expected}_B_cost{cost}.json.gz";done=dest/"accepted.json"
        if done.exists():
            a=load(done);require(a["plan_sha256"]==digest and a["receipt_sha256"]==sha(receipt),"resume receipt identity")
        else:
            require(not receipt.exists(),"unaccepted receipt exists; inspect/quarantine first")
            # Clean environment: no inherited research knobs, credentials, or adaptive state.
            env={k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL","DOTNET_ROOT","DOTNET_GCHeapHardLimit","DOTNET_gcServer","DOTNET_PROCESSOR_COUNT") if k in os.environ}
            flags={**c.get("common_env",{}),**config.get("env",{})}
            forbidden={"RESEARCH_CP220F_GROWTH","RESEARCH_CP201_PORTFOLIO","RESEARCH_CP220F4_PAIRWISE","RESEARCH_CP220F4_COHORT","RESEARCH_CONFIGS","RESEARCH_COST","RESEARCH_PATH","RESEARCH_MAX_POSITIONS","RESEARCH_SEED_NO_DD_HALT","BTC_INPUT","MACRO_DATA","SEED_DATA","CP201_SHADOW_FILE","CP220F4_SHADOW_CAPITAL","CP220F4_REFERENCE_ONLY"}
            for k,v in flags.items():
                require(k not in forbidden and (k.startswith("RESEARCH_") or k.startswith("BTC_") or k in {"ADAPTIVE_GUARD","XAU_START_UTC","RIZAN_REPLAY_SLOW"}),"unexpected research flag: "+k)
                require(isinstance(v,str),"flag value")
                if v.startswith("file:"):v=str(locked_file(v[5:]))
                elif v.startswith("dir:"):v=str(locked_dir(v[4:]))
                else:require("/" not in v and "\\" not in v,"unlocked flag path")
                env[k]=v
            env.update(BTC_INPUT=str(btc),MACRO_DATA=str(macro),SEED_DATA=str(seed),RESEARCH_CONFIGS=str(p),RESEARCH_COST=str(cost),RESEARCH_PATH="B",CP220F4_REFERENCE_ONLY="1",CP220F4_SHADOW_CAPITAL=str(capital))
            cmd=[str((runtime/"NovemberReplay").resolve()),str(xau),str(eur),str(dest/"out.json"),"annual",str(year),str(c["end_year"])]
            with (dest/"native.log").open("a") as f:
                run_native(cmd,env=env,stdout=f,stderr=subprocess.STDOUT)
            with gzip.open(receipt,"rt") as f:r=json.load(f)
            require(r["Summary"]["cfg"]["Name"]==expected+"_B","receipt ID")
            marks(r,birth,capital,cost,cutoff)
            expected_balance=c.get("expected_reference_balances",{}).get(mode,{}).get(str(cost))
            if expected_balance is not None:
                require(abs(r["Summary"]["EndingBalance"]-expected_balance)<=max(1e-6,abs(expected_balance)*1e-10),"protected donor endpoint parity failed; stop before generating further cohorts")
            print(cid,mode,cost,r["Summary"]["EndingBalance"],flush=True)
            a={"plan_sha256":digest,"receipt_sha256":sha(receipt),"runtime_dll_sha256":plan["runtime_dll_sha256"],"profile_sha256":sha(p),"cost":cost,"mode":mode,"summary":r["Summary"]}
            atomic(done,a)
        return {"receipt":str(receipt.relative_to(out)),"receipt_sha256":a["receipt_sha256"]}
    cohorts=[];ids=set();tasks=[]
    for c in plan["cohorts"]:
        cid=c["id"];require(cid and all(k.isalnum() or k in "-_" for k in cid) and cid not in ids,"cohort ID")
        ids.add(cid);capital=c["capital"];birth=timestamp(c["birth_utc"]);cutoff=timestamp(c["cutoff_utc"]);year=birth.year
        require(birth.month==birth.day==1 and birth.hour==birth.minute==birth.second==birth.microsecond==0,"year start required")
        require(isinstance(capital,(int,float)) and not isinstance(capital,bool) and math.isfinite(capital) and capital>0,"capital")
        inp=c["inputs"];xau=locked_file(inp["xau"]);eur=locked_file(inp["eur"]);btc=locked_file(inp["btc"]);macro=locked_file(inp["macro"]);seed=locked_dir(inp["seed_dir"])
        arms={}
        for mode in MODES:
            config=c["profiles"][mode];p=locked_file(config["file"]);profile=load(p)
            expected=c["profile_ids"][mode]
            require(len(profile)==1 and profile[0]["Id"]==expected and profile[0]["Year"]==year and profile[0]["EndYear"]==c["end_year"],"profile identity/window")
            require(expected and all(k.isalnum() or k in "-_" for k in expected),"profile ID")
            arms[mode]={}
            for cost in (1,2):

                args=(c,cid,birth,cutoff,year,capital,xau,eur,btc,macro,seed,mode,config,p,expected,cost)
                tasks.append((cid,arms[mode],str(cost),args))
        cohorts.append({"id":cid,"arms":arms})
    require(plan["primary_id"] in ids,"primary cohort not run")
    primary=[task for task in tasks if task[0]==plan["primary_id"]]
    require(len(primary)==6 and all("expected_reference_balances" in task[3][0] for task in primary),
            "six protected primary endpoints required before expansion")
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for phase in (primary,[task for task in tasks if task[0]!=plan["primary_id"]]):
            results=pool.map(lambda task: run(*task[3]),phase)
            for task,receipt_record in zip(phase,results,strict=True):
                task[1][task[2]]=receipt_record
    atomic(manifest_path,{"schema":"CP220F4C_NATIVE_COHORT_V1","provenance":"ACTUAL_NATIVE_REPLAY","plan":"plan.json","plan_sha256":digest,"cohorts":cohorts})
    print(manifest_path)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--plan",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--runtime",type=Path,required=True);p.add_argument("--jobs",type=int,default=1);a=p.parse_args();p.error("--jobs must be positive") if a.jobs<1 else None;main(a.plan,a.out,a.runtime.resolve(),a.jobs)
