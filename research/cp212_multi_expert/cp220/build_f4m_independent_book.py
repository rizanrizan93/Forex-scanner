#!/usr/bin/env python3
"""Append authenticated native G-only evidence to an existing protected book.
Independent cohorts have genuine native paired receipts, never rescaled equity.
All marks are strictly prior and preserve existing base bytes.
"""
import argparse,csv,gzip,json
from pathlib import Path
from build_f4_cohort_book import marks, require, sha, timestamp, fmt
DLL="9d87008c55015724bbb5ea8f1375f7a151e5cd188a558841ed3ef9260f42cf34"

def build(base,base_hash,reference_dirs,output):
    require(sha(base)==base_hash,"base book hash")
    with base.open() as f:
        reader=csv.DictReader(f)
        require(reader.fieldnames==["cohort","birth_utc","mark_utc","mode","quality","normal","stress"],"base schema")
        existing={x["cohort"] for x in reader}
    appended=[];audit=[];seen=set(existing)
    for d in reference_dirs:
        cp=d/"reference_contract.json";contract=json.loads(cp.read_text())
        require(contract["schema"]=="CP220F4M_NATIVE_G_REFERENCE_V1" and contract["runtime_sha256"]==DLL and contract["costs"]==[1,2],"reference contract")
        cid=contract["cohort"];require(cid not in seen,"duplicate cohort");seen.add(cid)
        birth=timestamp(contract["birth_utc"]);cutoff=timestamp(contract["cutoff_utc"]);capital=contract["capital"]
        require(capital>0 and cutoff>birth,"capital or cutoff")
        gp=d/"profile.json";profile=json.loads(gp.read_text())[0]
        require(sha(gp)==contract["G_profile_sha256"] and profile["EarlyMask"]==7 and profile["EarlyThreshold"]==1e100 and profile["Seed"] is None and profile["Year"]==birth.year,"G reference profile")
        paired=[];hashes={}
        for cost in (1,2):
            receipt=d/str(cost)/f'{profile["Id"]}_B_cost{cost}.json.gz'
            a=json.loads((d/str(cost)/"accepted.json").read_text())
            require(a["contract_sha256"]==sha(cp) and a["receipt_sha256"]==sha(receipt) and a["profile_sha256"]==sha(gp) and a["runtime_sha256"]==DLL and a["capital"]==capital and a["cohort"]==cid,"accepted reference identity")
            with gzip.open(receipt,"rt") as stream:r=json.load(stream)
            require(r["Summary"]["cfg"]["Name"]==profile["Id"]+"_B" and r["Summary"]["EndingBalance"]==a["balance"],"reference endpoint")
            series,_=marks(r,birth,capital,cost,cutoff)
            paired.append(series);hashes[str(cost)]=sha(receipt)
        dates=sorted(paired[0].keys()&paired[1].keys())
        require(dates,"no paired native marks")
        for at in dates:appended.append([cid,fmt(birth),fmt(at),"G","FRESH",repr(paired[0][at]),repr(paired[1][at])])
        audit.append({"cohort":cid,"capital":capital,"birth":fmt(birth),"paired_marks":len(dates),"receipt_hashes":hashes,"contract_hash":sha(cp)})
    require(appended,"independent G evidence required")
    with output.open("xb") as f:
        data=base.read_bytes();require(data.endswith(b"\n"),"base newline");f.write(data)
    with output.open("a",newline="") as f:csv.writer(f,lineterminator="\n").writerows(appended)
    return {"base_sha256":base_hash,"expanded_sha256":sha(output),"references":audit,"provenance":"ACTUAL_NATIVE_REFERENCE_ONLY"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,required=True);p.add_argument("--base-sha256",required=True)
    p.add_argument("--reference-dirs",nargs="+",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();r=build(a.base,a.base_sha256,a.reference_dirs,a.out)
    a.out.with_suffix(".json").write_text(json.dumps(r,indent=2)+"\n");print(json.dumps(r,indent=2))
