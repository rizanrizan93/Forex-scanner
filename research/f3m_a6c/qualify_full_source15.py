#!/usr/bin/env python3
"""Full historical A6C raw generation and CP117 admission parity.
Requires verified original prices and the pinned source package.
No raw candidate tape is passed to the generator; expected SHA256 only.
No broker connection. Output dir must be new. Never commit raw inputs publicly.
"""
import argparse,hashlib,json,pathlib,subprocess,struct
p=argparse.ArgumentParser()
for n in ("runtime","prices","source","seed_reference","output"):p.add_argument("--"+n,type=pathlib.Path,required=True)
a=p.parse_args();R,P,T,S,O=[getattr(a,n).resolve() for n in ("runtime","prices","source","seed_reference","output")]
def sha(path):
 with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def verify(path,h):
 v=sha(path)
 if v!=h:raise RuntimeError(f"HASH_MISMATCH {path} {v} expected {h}")
 return v
prices=["e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865","be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e"]
raw=["a636c5d63b609d33851de5be30dc6d9a7a6f3206d4f394aa28756c8e9f786f85","432a7a88c78581300b9cce55b5fbad3c7973efcedf901e577004339d009f0b70"]
seeds=["28c192950188a8dad1afd8fa92a79e4ca8480c2be1ff0c7985ae3aeaf0d1a875","9cb102aa76538131d6e447b26cf6d8b1c8c7c67ee6300ed138508b2de5969f28"]
for q in (R,T):subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=q,check=True,stdout=subprocess.DEVNULL)
names=("eur","xau")
for i,n in enumerate(names):verify(P/(n+".csv"),prices[i]);verify(S/f"base40057_symbol{i}.bin",seeds[i])
O.mkdir(parents=True,exist_ok=False)
def run(cmd,log):
 with log.open("w") as f:subprocess.run(cmd,check=True,stdout=f,stderr=subprocess.STDOUT)
native=str(R/"NovemberReplay")
outs=[O/f"source15_symbol{i}.bin" for i in range(2)]
run([native,"--f3m-a6c-source15",str(P/"eur.csv"),str(P/"xau.csv"),*[str(q) for q in outs]],O/"raw.log")
report=[]
orig=T/"cp136/research/rizan_v7_20261204/cp17/source15/profile.json"
geom=T/"cp136/research/rizan_v8_unified_20261205/cp117_frozen/profile.json"
for i,n in enumerate(names):
 h=verify(outs[i],raw[i]);dest=O/f"base40057_symbol{i}.bin"
 run([native,"--f3m-a6-seed-parity",str(i),str(P/(n+".csv")),str(outs[i]),str(orig),str(geom),str(S/dest.name),str(dest)],O/(n+".log"))
 report.append({"symbol":n,"raw_rows":outs[i].stat().st_size//40,"raw_sha256":h,"seed_rows":dest.stat().st_size//40,"seed_sha256":verify(dest,seeds[i]),"exact":True})
(O/"RESULT.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
