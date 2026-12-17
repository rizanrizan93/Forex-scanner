#!/usr/bin/env python3
"""Verify C# historical seed admission against exact CP136A evidence.
Use A5 independently regenerated raw candidates. Neither the expected seed
nor any future price is passed to the trial book itself. Private prices stay local.
"""
import argparse,hashlib,json,pathlib,subprocess,struct
p=argparse.ArgumentParser()
for n in ("runtime","prices","seed","source","output"):p.add_argument("--"+n,type=pathlib.Path,required=True)
a=p.parse_args()
R,P,S,T,O=[getattr(a,n).resolve() for n in ("runtime","prices","seed","source","output")]
def sha(path):
 with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def verify(path,expected):
 h=sha(path)
 if h!=expected:raise RuntimeError(f"HASH_MISMATCH {path} {h}")
 return h
expected_prices=["e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865","be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e"]
expected_raw=["a636c5d63b609d33851de5be30dc6d9a7a6f3206d4f394aa28756c8e9f786f85","432a7a88c78581300b9cce55b5fbad3c7973efcedf901e577004339d009f0b70"]
expected_seed=["28c192950188a8dad1afd8fa92a79e4ca8480c2be1ff0c7985ae3aeaf0d1a875","9cb102aa76538131d6e447b26cf6d8b1c8c7c67ee6300ed138508b2de5969f28"]
orig=T/"cp136/research/rizan_v7_20261204/cp17/source15/profile.json"
geo=T/"cp136/research/rizan_v8_unified_20261205/cp117_frozen/profile.json"
for x in (R,T):subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=x,check=True,stdout=subprocess.DEVNULL)
O.mkdir(parents=True,exist_ok=False)
results=[]
for sid,symbol in enumerate(("eur","xau")):
 price=P/(symbol+".csv");raw=S/f"source15_symbol{sid}.bin";ref=S/f"base40057_symbol{sid}.bin"
 verify(price,expected_prices[sid]);verify(raw,expected_raw[sid]);verify(ref,expected_seed[sid])
 out=O/f"base40057_symbol{sid}.bin"
 cmd=[str(R/"NovemberReplay"),"--f3m-a6-seed-parity",str(sid),str(price),str(raw),str(orig),str(geo),str(ref),str(out)]
 r=subprocess.run(cmd,text=True,capture_output=True)
 (O/f"{symbol}.log").write_text(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError(f"NATIVE_FAILURE {symbol}: {r.stderr}")
 report=json.loads(r.stdout.splitlines()[-1]);report["sha256"]=verify(out,expected_seed[sid]);results.append(report)
 print(json.dumps(report),flush=True)
(O/"RESULT.json").write_text(json.dumps(results,indent=2)+"\n")
