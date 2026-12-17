#!/usr/bin/env python3
"""Causal birth-age restriction for a frozen native cohort universe.
No absolute-year policy, no return-based pruning. Output preserves input bytes
and order. A zero-row result is not an admissible F4B book: use F3 fallback
(with A/B disabled) and record the missing evidence, not fabricated observations.
"""
import argparse,hashlib,datetime as dt
from pathlib import Path
LOCK="60dafa013425b04f7a5edbb8c55e3b04a2b6c36b9404b252f0641d175c051619"
HEADER=b"cohort,birth_utc,mark_utc,mode,quality,normal,stress\n"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def timestamp(s):
    t=dt.datetime.fromisoformat(s.decode().replace("Z","+00:00"))
    if t.utcoffset()!=dt.timedelta(0):raise ValueError("UTC required")
    return t
def filter_book(source,out,birth):
    if sha(source)!=LOCK:raise ValueError("global native evidence hash mismatch")
    if out.exists():raise FileExistsError(out)
    birth=timestamp(birth.encode());selected=[];ids=set()
    with source.open("rb") as f:
        if next(f)!=HEADER:raise ValueError("schema")
        for line in f:
            v=line.rstrip(b"\n").split(b",")
            if len(v)!=7 or timestamp(v[2])<=timestamp(v[1]):raise ValueError("invalid chronology")
            if timestamp(v[1])<=birth:selected.append(line);ids.add(v[0])
    if not selected:return {"status":"NO_ELIGIBLE_COHORT_F3_FALLBACK","rows":0}
    out.write_bytes(HEADER+b"".join(selected))
    return {"status":"FILTERED","rows":len(selected),"cohorts":sorted(x.decode() for x in ids),"sha256":sha(out)}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--birth",required=True);a=p.parse_args()
    print(filter_book(a.source,a.out,a.birth))
