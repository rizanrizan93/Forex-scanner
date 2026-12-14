#!/usr/bin/env python3
"""CP212H: isolated native rolling runner. No LIVE, no synthetic market data.
Manifest is a private JSON with 'files': {relative_path: sha256}, 'runtime'
(path to NovemberReplay), 'xau','eur','btc','btc_loader','profile','seed_dir','market_dir',
'macro','paired' (paths relative to manifest), and 'execution': {'path':'B','flags': {...}} from a pinned donor launch receipt. Include every file in runtime,
seed and market dirs. Hash integrity alone does not certify causal provenance.
"""
import argparse, csv, datetime as dt, gzip, hashlib, json, os, pathlib, subprocess, sys, shutil, tempfile
UTC=dt.timezone.utc
CUTOFF=dt.datetime(2026,10,9,20,59,tzinfo=UTC)
def stamp(s,btc_utc=False):
    t=dt.datetime.fromisoformat(s.strip().replace("Z","+00:00"))
    if t.tzinfo is None:
        if not btc_utc: raise ValueError("naive timestamp")
        t=t.replace(tzinfo=UTC)
    return t.astimezone(UTC)
def digest(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def plan():
    return [dict(id=f"rolling_{y}_{c}x",start=y,end=min(y+4,2026),
        cutoff=min(dt.datetime(y+5,1,1,tzinfo=UTC),CUTOFF).isoformat(),
        cost=c,full5=y<=2021) for y in range(2012,2027) for c in (1,2)]
def preflight(path):
    m=json.loads(path.read_text()); root=path.resolve().parent
    def resolve(k): 
        p=(root/k).resolve()
        if not p.is_relative_to(root): raise ValueError("path outside private bundle")
        return p
    files={resolve(k):v.lower() for k,v in m["files"].items()}
    for p,h in files.items():
        if not p.is_file() or digest(p)!=h: raise ValueError(f"missing/hash mismatch: {p}")
    req={k:resolve(m[k]) for k in ("runtime","xau","eur","btc","btc_loader","profile","seed_dir","market_dir","macro","paired")}
    for k in ("runtime","xau","eur","btc","btc_loader","profile","macro","paired"):
        if req[k] not in files: raise ValueError(f"unpinned {k}")
    for d in (req["runtime"].parent,req["seed_dir"],req["market_dir"]):
        if not d.is_dir() or any(p.resolve() not in files for p in d.rglob("*") if p.is_file()):
            raise ValueError(f"missing or unpinned directory: {d}")
    if req["market_dir"]/"market_daily.csv" not in files: raise ValueError("market_daily missing")
    p=json.loads(req["profile"].read_text())
    if len(p)!=1 or not p[0].get("Seed") or p[0]["Seed"].get("HandoffGate","off")!="off" or p[0]["Seed"].get("SeedOnly",False):
        raise ValueError("require one CAAE native profile with no date gate")
    execution=m["execution"]; way=execution["path"]; flags=execution["flags"]
    if way not in ("A","B") or not isinstance(flags,dict): raise ValueError("invalid pinned execution")
    forbidden={"RESEARCH_CONFIGS","RESEARCH_PATH","RESEARCH_COST","RESEARCH_CAAE_SHADOW",
        "RESEARCH_CP212_ADMISSION","RESEARCH_GROWTH_BRAIN","RESEARCH_CP198_HYBRID",
        "RESEARCH_CP182_DONOR","RESEARCH_CP187_REFERENCE","RESEARCH_CP180_JOINT",
        "RESEARCH_SEED_NO_DD_HALT","RESEARCH_ROUTER_EXPORT_ONLY","RESEARCH_GROWTH_BRAIN_EXPORT_ONLY"}
    if any(not k.startswith("RESEARCH_") or k in forbidden or not isinstance(v,str) for k,v in flags.items()):
        raise ValueError("invalid/conflicting research flags")
    return req,p[0],way,flags
def prefix(src,dst,end,btc_utc=False):
    count=0; last=None
    with src.open("r",encoding="utf-8",newline="") as f,dst.open("x",encoding="utf-8",newline="") as g:
        header=f.readline()
        if not header: raise ValueError("empty input")
        g.write(header)
        for line in f:
            at=stamp(line.split(",",1)[0],btc_utc)
            if last is not None and at<=last: raise ValueError(f"nonmonotonic {src}")
            if at>=end: break
            last=at;count+=1;g.write(line)
    if not count or last<end-dt.timedelta(days=7): raise ValueError(f"insufficient coverage {src}: {last}")
    return {"rows":count,"last":last.isoformat(),"sha256":digest(dst)}
def run(manifest,out,starts=None):
    req,base,way,flags=preflight(manifest)
    out.mkdir(parents=True,exist_ok=False)
    rows=[r for r in plan() if starts is None or r["start"] in starts]
    if not rows: raise ValueError("no eligible starts")
    (out/"plan.json").write_text(json.dumps(rows,indent=2))
    results=[]
    for end in sorted({r["cutoff"] for r in rows}):
        with tempfile.TemporaryDirectory(prefix="prefix_",dir=out) as prefix_dir:
            d=pathlib.Path(prefix_dir)
            target=stamp(end)
            meta={k:prefix(req[k],d/(k+".csv"),target) for k in ("xau","eur")}
            with req["btc"].open() as f:
                next(f); first=stamp(next(f).split(",",1)[0],True)
            if target<=first:
                # Original CP136A loader-only January 2019 input. No BTC event may
                # execute in pre-2019 windows; validate the original hash.
                if digest(req["btc_loader"])!="14489ebc311c8a4279c2be105ad04c2fcaa332760c201347b447bc9f4f6de567":
                    raise ValueError("unverified BTC loader")
                shutil.copyfile(req["btc_loader"],d/"btc.csv")
                meta["btc"]={"sha256":digest(d/"btc.csv"),"loader_only":True,"first_real_utc":first.isoformat()}
            else:
                meta["btc"]=prefix(req["btc"],d/"btc.csv",target,True)
                meta["btc"]["loader_only"]=False
            (d/"input_hashes.json").write_text(json.dumps(meta,indent=2))
            for arm in [r for r in rows if r["cutoff"]==end]:
                a=out/arm["id"];a.mkdir()
                config=a/"profile.json"
                config.write_text(json.dumps([{**base,"Id":arm["id"],"Year":arm["start"],"EndYear":arm["end"]}],separators=(",",":")))
                env={k:v for k,v in os.environ.items() if not k.startswith(("RESEARCH_","CP1","CP2","RIZAN_","BTC_","SEED_","MACRO_"))}
                env.update(flags)
                env.update(BTC_INPUT=str(d/"btc.csv"),SEED_DATA=str(req["seed_dir"]),MACRO_DATA=str(req["macro"]),
                    RESEARCH_CAAE_SHADOW=str(req["market_dir"]),RESEARCH_CONFIGS=str(config),
                    RESEARCH_COST=str(arm["cost"]),RESEARCH_PATH=way,RESEARCH_CP212_ADMISSION="1",
                    CP212_PROFILE_SHA256=digest(config),CP212_PAIRED_FILE=str(req["paired"]),
                    CP212_PAIRED_SHA256=digest(req["paired"]),CP212G_TRACE_FILE=str(a/"attempts.json"))
                result_dir=a/"out";result_dir.mkdir()
                cmd=[str(req["runtime"]),str(d/"xau.csv"),str(d/"eur.csv"),str(result_dir/"result.json"),"full",str(arm["start"]),str(arm["end"])]
                (a/"run_identity.json").write_text(json.dumps({"command":cmd,"flags":flags,"path":way,
                    "manifest_sha256":digest(manifest),"profile_sha256":digest(config),"input_prefix":meta},indent=2))
                with (a/"run.log").open("w") as log:
                    rc=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,cwd=a).returncode
                receipt=result_dir/(arm["id"]+"_"+way+"_cost"+str(arm["cost"])+".json.gz")
                record={**arm,"exit":rc,"status":"FAILED_OR_MISSING_RECEIPT"}
                if rc==0 and receipt.is_file():
                    with gzip.open(receipt,"rt") as f: data=json.load(f)
                    s=data["Summary"];actual=stamp(s["ActualCutoff"]);target=stamp(end)
                    coverage=target-dt.timedelta(days=7)<=actual<=target and (arm["full5"] or actual==target)
                    valid=s["TotalContributions"]==100 and s["ErrorCount"]==0 and s["OpenPositions"]==0 and s["TerminalForcedCloses"]==0 and not s.get("AccountingBlock",False) and not s.get("Quarantined",False) and coverage and (not meta["btc"]["loader_only"] or s["BtcBaskets"]==0)
                    record.update(status="NATIVE_RECEIPT_UNQUALIFIED_MC_PENDING" if valid else "INVALID_RECEIPT",
                        receipt_sha256=digest(receipt),profile_sha256=digest(config),ending=s["EndingBalance"],
                        dd=s["MaxEquityDDPct"],margin=s["MaxObservedMarginPct"],baskets=s["Baskets"],
                        cutoff_actual=s["ActualCutoff"],forced_closes=s["TerminalForcedCloses"],mc_p95=None)
                results.append(record)
                (out/"results.json").write_text(json.dumps(results,indent=2))
                print(json.dumps(record),flush=True)
    return results
def selftest():
    p=plan()
    assert len(p)==30 and len({x["id"] for x in p})==30
    assert sum(x["full5"] for x in p)==20
    assert p[0]["start"]==2012 and p[0]["end"]==2016
    assert p[-1]["start"]==2026 and p[-1]["cutoff"]==CUTOFF.isoformat()
    assert all({r["cost"] for r in p if r["start"]==y}=={1,2} for y in range(2012,2027))
    print("CP212H PLAN SELFTEST PASS 5/5; NO MARKET REPLAY")
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--plan",action="store_true");ap.add_argument("--selftest",action="store_true")
    ap.add_argument("--manifest",type=pathlib.Path);ap.add_argument("--out",type=pathlib.Path);ap.add_argument("--preflight",action="store_true")
    ap.add_argument("--starts",type=int,nargs="+",choices=range(2012,2027))
    a=ap.parse_args()
    if a.selftest: selftest()
    elif a.plan: print(json.dumps(plan(),indent=2))
    elif a.manifest and a.preflight: preflight(a.manifest);print("HASH PREFLIGHT PASS; NO MARKET REPLAY")
    elif a.manifest and a.out: run(a.manifest,a.out.resolve(),a.starts)
    else: ap.error("private manifest required; use --plan or --selftest without data")
