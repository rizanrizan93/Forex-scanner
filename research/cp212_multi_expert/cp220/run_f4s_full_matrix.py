#!/usr/bin/env python3
"""Resume the CP220F4S full-data matrix, verify native terminal receipts.
Requires recovered private input root and prior F4S runtime artifact. No Work.
Run costs sequentially in memory-constrained environments. Each native process
loads common tapes once; every annual start creates a distinct $100 wallet.
"""
import argparse,gzip,hashlib,json,os,subprocess,tempfile
from pathlib import Path
DLL="ad12357c0711186e7d99e6cb9a43829dd5ea985f5f46695efeeb65705022fe34"
UPSTREAM_NORMAL_RECEIPTS={
    2012: "dcc4ef726e8c7352e7d19f81c5cc3fbc00864d07a618445e21f724a08ec19efe",
    2013: "9ed577dff4a75540d1ba1901f9dd11dc943a971f5965c177b924c74d9c122b37",
}
PRICE_LOCKS={"xau_2012_2026.csv":"be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e","eur_2012_2026.csv":"e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865","btc_cutoff.csv":"1a789e0f8f461addc40bb03adf57eb387d55492816548f28db0160786941caeb"}
RECOVERED_LOCKS={"pilot/profiles/original_cp136a.json":"00cf0a1c12a2c0becab7420066f72f15c451cf17e892e486c9bcdac500b60276","priority/2025/native/plan.json":"fff6d796cee457541aa50c273234e351b18a6a5f20f5ee0dd7508d9209bc055c","prepared/2025/macro_off.json":"37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570","pilot/seed/base40057_symbol0.bin":"28c192950188a8dad1afd8fa92a79e4ca8480c2be1ff0c7985ae3aeaf0d1a875","pilot/seed/base40057_symbol1.bin":"9cb102aa76538131d6e447b26cf6d8b1c8c7c67ee6300ed138508b2de5969f28"}
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(p.read_text())
def save(p,obj):
    fd,name=tempfile.mkstemp(prefix=p.name+".",suffix=".tmp",dir=p.parent)
    tmp=Path(name)
    try:
        with os.fdopen(fd,"w") as stream:
            json.dump(obj,stream,indent=2)
            stream.write("\n")
        tmp.replace(p)
    finally:
        tmp.unlink(missing_ok=True)
def profile(recovered,year,end,pid):
    p=read(recovered/"pilot/profiles/original_cp136a.json")[0]
    p.update(Id=pid,Year=year,EndYear=end,EarlyMask=7,EarlyThreshold=1e100)
    return p
def upstream_keys(path):
    if path is None:
        return set()
    prior=read(path)
    assert prior["runtime_dll_sha256"]==DLL and prior["expected_arms"]==32
    assert prior["completed_arms"]==len(prior["rows"])==len(UPSTREAM_NORMAL_RECEIPTS)
    assert {row["start"]:row["receipt_sha256"] for row in prior["rows"]}==UPSTREAM_NORMAL_RECEIPTS
    assert all(row["cost"]==1 and row["end"]==row["start"]+4 for row in prior["rows"])
    return {(f"F4S_R{row['start']}",row["cost"]) for row in prior["rows"]}
def collect(root,recovered):
    by={}
    for c in (1,2):
        for d in sorted((root/"f4s_matrix").glob(f"{c}*")):
            m=d/"out.json.metrics.json"; p=d/"profiles.json"
            if not m.exists() or not p.exists():continue
            try:metrics=read(m)
            except json.JSONDecodeError:continue
            profiles={x["Id"]:x for x in read(p)}
            for e in metrics:
                pid=e["Profile"]["Id"];cfg=profiles[pid];y=cfg["Year"];end=cfg["EndYear"]
                assert (pid=="F4S_CONTINUOUS" and y==2012 and end==2026) or (2012<=y<=2026 and pid==f"F4S_R{y}" and end==min(y+4,2026))
                expected=profile(recovered,y,end,pid)
                assert cfg==expected and all(e["Profile"].get(k)==v for k,v in expected.items())
                assert e["Cost"]==c and e["Path"]=="B"
                rp=d/f"{pid}_B_cost{c}.json.gz"
                if not rp.exists():continue
                with gzip.open(rp,"rt") as f:r=json.load(f)
                s=r["Summary"];seed=r["SeedAudit"]
                assert s["cfg"]["Name"]==pid+"_B" and s["cfg"]["Cost"]==c and s["cfg"]["Leverage"]==200 and not s["cfg"]["Adverse"]
                assert s["TotalContributions"]==100 and not r["CashFlows"] and seed["RecoveryEnabled"] and not r["CP220F"]["Enabled"]
                assert not s["AccountingBlock"] and not s["Quarantined"] and s["ErrorCount"]==s["OpenPositions"]==0 and not r["Open"] and not r["Errors"]
                b=s["EndingBalance"];assert b==e["Summary"]["EndingBalance"]
                er=abs(100+sum(t["Pnl"] for t in r["Ledger"])-b);eo=abs(100+sum(t["NetProfit"] for t in r["OrderLedger"])-b)
                assert max(er,eo)<=max(1e-6,abs(b)*1e-10)
                expected_cut="2026-10-09T20:59:00" if end==2026 else f"{end+1}-01-01T00:00:00"
                assert s["ActualCutoff"].rstrip("Z")==expected_cut,(pid,s["ActualCutoff"])
                row={"profile":pid,"scope":"CONTINUOUS" if pid=="F4S_CONTINUOUS" else "ROLLING","start":y,"end":end,"cost":c,"balance":b,"dd":s["MaxEquityDDPct"],"margin":s["MaxObservedMarginPct"],"baskets":s["Baskets"],"orders":len(r["OrderLedger"]),"PF":s["PF"],"terminal_forced_closes":s["TerminalForcedCloses"],"actual_cutoff":s["ActualCutoff"],"seed_entries":seed["Entries"],"seed_budget_blocks":seed["RecoveryBudgetBlocks"],"receipt_sha256":sha(rp),"receipt_relpath":str(rp.relative_to(root)),"ledger_residual":er,"order_residual":eo,"annual":r["Annual"]}
                key=(pid,c)
                if key in by:assert row["receipt_sha256"]==by[key]["receipt_sha256"],("duplicate conflict",key)
                by[key]=row
                save(rp.parent/(rp.name+".accepted.json"),row)
    save(root/"F4S_MATRIX_STATUS.json",{"classification":"ACTUAL_NATIVE_TERMINAL_MATRIX_PARTIAL_OR_COMPLETE","expected_arms":32,"completed_arms":len(by),"runtime_dll_sha256":DLL,"rows":sorted(by.values(),key=lambda r:(r["scope"],r["start"],r["cost"]))})
    return by
def main(a):
    root=a.root.resolve();h=a.recovered.resolve();rt=h/"f4s/runtime"
    for p,v in PRICE_LOCKS.items():assert sha(root/p)==v,(p,"price lock")
    for p,v in RECOVERED_LOCKS.items():assert sha(h/p)==v,(p,"recovery lock")
    assert sha(rt/"NovemberReplay.dll")==DLL
    subprocess.run(["sha256sum","--quiet","-c","SHA256SUMS"],cwd=rt,check=True)
    done=collect(root,h)
    archived=upstream_keys(a.upstream_summary)
    print(len(done.keys()|archived),"/32 terminal,",len(done),"locally verified",flush=True)
    if a.collect_only:return
    assert a.cost and all(2012<=y<=2026 for y in a.years)
    profiles=[profile(h,y,min(y+4,2026),f"F4S_R{y}") for y in a.years]+([profile(h,2012,2026,"F4S_CONTINUOUS")] if a.continuous else [])
    profiles=[p for p in profiles if (p["Id"],a.cost) not in done.keys()|archived]
    if not profiles:return
    n=1
    while (d:=root/"f4s_matrix"/f"{a.cost}_resume{n:03}").exists():n+=1
    d.mkdir(parents=True);save(d/"profiles.json",profiles)
    env={k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL","DOTNET_ROOT") if k in os.environ}
    env.update(read(h/"priority/2025/native/plan.json")["cohorts"][0]["common_env"])
    env.update(DOTNET_GCHeapHardLimit="0xA0000000",DOTNET_gcServer="0",DOTNET_PROCESSOR_COUNT="1",BTC_INPUT=str(root/"btc_cutoff.csv"),MACRO_DATA=str(h/"prepared/2025/macro_off.json"),SEED_DATA=str(h/"pilot/seed"),RESEARCH_CONFIGS=str(d/"profiles.json"),RESEARCH_COST=str(a.cost),RESEARCH_PATH="B",RESEARCH_CP220F4_RECOVERY_SEED="1",RESEARCH_CP220F4_OPPORTUNITY_AUDIT="0")
    with (d/"native.log").open("w") as f:
        rc=subprocess.run([str(rt/"NovemberReplay"),str(root/"xau_2012_2026.csv"),str(root/"eur_2012_2026.csv"),str(d/"out.json"),"annual","2012","2026"],env=env,stdout=f,stderr=subprocess.STDOUT).returncode
    done=collect(root,h)
    print(len(done.keys()|archived),"/32 terminal,",len(done),"locally verified",flush=True)
    if rc:raise SystemExit(rc)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--recovered",type=Path,required=True)
    p.add_argument("--cost",type=int,choices=[1,2]);p.add_argument("--years",type=int,nargs="*",default=list(range(2012,2027)))
    p.add_argument("--continuous",action="store_true");p.add_argument("--collect-only",action="store_true")
    p.add_argument("--upstream-summary",type=Path,help="skip the two frozen upstream normal receipt identities")
    main(p.parse_args())

