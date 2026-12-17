#!/usr/bin/env python3
"""Rebuild CP136A full seed inputs from pinned SOURCE15 and CP103/117.
No frozen seed tape is used for generation. Only its SHA256 is a reference.
Run with Python 3.13.5, NumPy 2.3.5, pandas 2.2.3 and compatible numba.
Input directory: exact continuous eur.csv and xau.csv from A4.
Source directory: extracted f3m-a5-pinned-seed-source artifact.
Output directory must be new. Raw prices and derived tapes stay local.
"""
from pathlib import Path
import argparse,sys,hashlib,json,subprocess,tempfile
import numpy as np,pandas as pd
p=argparse.ArgumentParser()
for n in ("inputs","source","output"):p.add_argument("--"+n,type=Path,required=True)
a=p.parse_args();I,S,O=[getattr(a,n).resolve() for n in ("inputs","source","output")]
base=S/"cp136/research/rizan_v8_unified_20261205"
sys.path.insert(0,str(base))
import regenerate_source15 as g
# Only source retrieval differs: replace git show with bytes from the pinned
# source archive, whose member digests are checked below. No model rule changes.
g.git_file=lambda path:(S/"geometry"/path).read_bytes()
policy=json.loads((base/"CP48_SOURCE15_FIXED_POLICY.json").read_text())["fixed_filter_flags"]
def sha(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
lock=json.loads((base/"caae/cp136a_frozen/FREEZE_LOCK.json").read_text())["sha256"]
for name in ("eur","xau"):
 if sha(I/(name+".csv"))!=lock["corrected_"+name]:raise ValueError("EXACT_PRICE_INPUT_REQUIRED "+name)
subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=S,check=True)
O.mkdir(parents=True,exist_ok=False)
inputs=O/"inputs";inputs.mkdir()
for name in ("eur","xau"):(inputs/f"{name}_2012_2026.csv").symlink_to(I/(name+".csv"))
full=pd.Timestamp("2026-10-09T21:00:00Z");cut=pd.Timestamp("2016-01-01T00:00:00Z")
with tempfile.TemporaryDirectory() as tmp:
 m=g.import_generator(tmp)
 raw,_=g.build(inputs,full,m,policy)
 for i,x in enumerate(raw):
  target=O/f"source15_symbol{i}.bin";x.tofile(target)
  print("RAW",i,len(x),sha(target),flush=True)
 pre=O/"prefix";pre.mkdir()
 for name in ("eur","xau"):
  with (I/(name+".csv")).open("rb") as f,(pre/f"{name}_2012_2026.csv").open("wb") as h:
   h.write(next(f))
   for line in f:
    if line[:10]>=b"2016-01-01":break
    h.write(line)
 prefixes,_=g.build(pre,cut,m,policy)
 for i,x in enumerate(raw):
  assert prefixes[i].tobytes()==x[x["t"]<int(cut.timestamp()//60)].tobytes(),f"RAW_PREFIX_{i}"
  print("RAW PREFIX PASS",i,len(prefixes[i]),flush=True)
sys.path.insert(0,str(base/"cp117_frozen"))
import cp103_bootstrap as b
cfg=json.loads((base/"cp117_frozen/profile.json").read_text())
bank={x["Id"]:x for x in cfg[0]["Seed"]["Modules"]}
b.mods={k:dict(v,**{z:bank[b.encode(k,0)][z] for z in ("Sl","Tp","Hold")}) for k,v in b.mods.items()}
results=[]
for sid,name in enumerate(("eur","xau")):
 d=pd.read_csv(I/(name+".csv"),usecols=["timestamp","open","high","low"]+(["spread"] if sid else []),parse_dates=["timestamp"],date_format="ISO8601").set_index("timestamp")
 x,_,info=b.choose(raw[sid],d,sid)
 prefix,_,_=b.choose(prefixes[sid],d[d.index<cut],sid)
 prefix_equal=prefix.tobytes()==x[x["t"]<int(cut.timestamp()//60)].tobytes()
 target=O/f"base40057_symbol{sid}.bin";x.tofile(target)
 h=sha(target);expected=lock["seed_"+name]
 row=dict(symbol=name,source15_rows=len(raw[sid]),seed_rows=len(x),sha256=h,expected_sha256=expected,exact=h==expected,prefix_equal=prefix_equal,raw_prefix_rows=len(prefixes[sid]),seed_prefix_rows=len(prefix),details=info)
 results.append(row);(O/"RESULT.json").write_text(json.dumps(results,indent=2)+"\n");print("SEED",json.dumps(row),flush=True)
if not all(r["exact"] and r["prefix_equal"] for r in results):raise RuntimeError("SEED_RECONSTRUCTION_NOT_EXACT")
print("PASS both full seed hashes and physical prefix",flush=True)
