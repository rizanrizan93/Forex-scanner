#!/usr/bin/env python3
"""Hash-locked one-pass historical SOURCE15+CP12A+CP103 qualification.
No archived signals are provided to the generator or trial book. No live orders.
"""
import argparse,hashlib,json,pathlib,subprocess
p=argparse.ArgumentParser()
for n in ("runtime","prices","source","output"):p.add_argument("--"+n,type=pathlib.Path,required=True)
a=p.parse_args();R,P,S,O=[getattr(a,n).resolve() for n in ("runtime","prices","source","output")]
def sha(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def verify(p,h):
 v=sha(p)
 if v!=h:raise RuntimeError(f"HASH_MISMATCH {p}: {v} != {h}")
 return v
for q in (R,S):subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=q,check=True,stdout=subprocess.DEVNULL)
verify(P/"eur.csv","e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865")
verify(P/"xau.csv","be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e")
orig=S/"cp136/research/rizan_v7_20261204/cp17/source15/profile.json"
geom=S/"cp136/research/rizan_v8_unified_20261205/cp117_frozen/profile.json"
cmd=[str(R/"NovemberReplay"),"--f3m-a6d-integrated",str(P/"eur.csv"),str(P/"xau.csv"),str(orig),str(geom),str(O)]
r=subprocess.run(cmd,check=True,text=True,capture_output=True)
print(r.stdout,flush=True)
expected={"source15_symbol0.bin":"a636c5d63b609d33851de5be30dc6d9a7a6f3206d4f394aa28756c8e9f786f85","source15_symbol1.bin":"432a7a88c78581300b9cce55b5fbad3c7973efcedf901e577004339d009f0b70","base40057_symbol0.bin":"28c192950188a8dad1afd8fa92a79e4ca8480c2be1ff0c7985ae3aeaf0d1a875","base40057_symbol1.bin":"9cb102aa76538131d6e447b26cf6d8b1c8c7c67ee6300ed138508b2de5969f28"}
result={name:{"rows":(O/name).stat().st_size//40,"sha256":verify(O/name,h)} for name,h in expected.items()}
(O/"RESULT.json").write_text(json.dumps({"native":json.loads(r.stdout.splitlines()[-1]),"hashes":result},indent=2)+"\n")
print(json.dumps(result,indent=2))
