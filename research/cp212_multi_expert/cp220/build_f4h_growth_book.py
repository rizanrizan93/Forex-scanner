#!/usr/bin/env python3
"""Append genuine G paired native marks to a protected I/X/M cohort book.
No synthetic scaling, lookahead, or interpolation. Keep base rows byte-for-byte.
"""
import argparse,csv,gzip,json
from pathlib import Path
from build_f4_cohort_book import marks,require,sha,timestamp,fmt

REFERENCE_DLL="9d87008c55015724bbb5ea8f1375f7a151e5cd188a558841ed3ef9260f42cf34"

def build(base, expected_base_hash, references, out):
    require(sha(base)==expected_base_hash,"protected base cohort hash mismatch")
    with base.open() as f:
        rows=list(csv.DictReader(f))
    require(rows and set(r["mode"] for r in rows)=={"I","X","M"},"base cohort schema")
    births={}
    for row in rows:
        cid=row["cohort"]
        birth=timestamp(row["birth_utc"])
        require(cid not in births or births[cid]==birth,"base cohort birth")
        births[cid]=birth
    appended=[]
    seen=set()
    for reference in references:
        spec=json.loads(reference.read_text())
        cid=spec["cohort"]
        require(cid in births and cid not in seen,"G needs distinct matching base cohort")
        seen.add(cid)
        birth=births[cid]
        cutoff=timestamp(spec["cutoff_utc"])
        cap=spec["capital"]
        root=reference.parent
        mp=root/spec["M_profile"]
        gp=root/spec["G_profile"]
        require(sha(mp)==spec["M_profile_sha256"] and sha(gp)==spec["G_profile_sha256"],"profile locks")
        m=json.loads(mp.read_text())[0]
        g=json.loads(gp.read_text())[0]
        require(m["EarlyMask"]==5 and m["EarlyThreshold"]==1000 and m["Seed"] is None,"M geometry")
        require(g==dict(m,Id=g["Id"],EarlyMask=7,EarlyThreshold=1e100),"only declared G changes")
        require(g["Year"]==birth.year and cap>0,"reference start and capital")
        series=[]
        for cost in (1,2):
            item=spec["arms"][str(cost)]
            receipt=root/item["receipt"]
            accepted=root/item["accepted"]
            a=json.loads(accepted.read_text())
            require(sha(receipt)==a["receipt_sha256"] and sha(gp)==a["profile_sha256"] and a["runtime_sha256"]==REFERENCE_DLL and a["locked_plan_sha256"]==spec["plan_sha256"],"accepted native identity")
            with gzip.open(receipt,"rt") as stream:
                r=json.load(stream)
            require(r["Summary"]["cfg"]["Name"]==g["Id"]+"_B" and r["Summary"]["EndingBalance"]==a["balance"],"native reference profile/endpoint")
            result,_=marks(r,birth,cap,cost,cutoff)
            series.append(result)
        dates=sorted(series[0].keys()&series[1].keys())
        require(dates,"no paired G marks")
        for at in dates:
            appended.append([cid,fmt(birth),fmt(at),"G","FRESH",repr(series[0][at]),repr(series[1][at])])
    require(appended,"G evidence required")
    with out.open("xb") as f:
        data=base.read_bytes()
        require(data.endswith(b"\n"),"base newline")
        f.write(data)
    with out.open("a",newline="") as f:
        csv.writer(f,lineterminator="\n").writerows(appended)
    return {"base_sha256":expected_base_hash,"expanded_sha256":sha(out),"G_cohorts":sorted(seen),"G_marks":len(appended)}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,required=True)
    p.add_argument("--base-sha256",required=True)
    p.add_argument("--references",type=Path,nargs="+",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(build(a.base,a.base_sha256,a.references,a.out),indent=2))
