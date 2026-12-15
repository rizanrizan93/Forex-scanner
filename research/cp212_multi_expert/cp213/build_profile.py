#!/usr/bin/env python3
"""Generate isolated CP213B research profile from hash-pinned CP136A.
This is a configuration generator, not an exact M5/CP200 donor reproduction."""
import argparse,hashlib,json,pathlib
p=argparse.ArgumentParser()
p.add_argument("--base",type=pathlib.Path,required=True)
p.add_argument("--variant",choices=("M5_XAU","CP136_GEOMETRY"),required=True)
p.add_argument("--start",type=int,required=True)
p.add_argument("--end",type=int,required=True)
p.add_argument("--output",type=pathlib.Path,required=True)
a=p.parse_args()
if not 2012<=a.start<=a.end<=2026: p.error("invalid window")
raw=a.base.read_bytes()
if hashlib.sha256(raw).hexdigest()!="00cf0a1c12a2c0becab7420066f72f15c451cf17e892e486c9bcdac500b60276": raise ValueError("CP136A original profile hash mismatch")
b=json.loads(raw)[0]
if a.variant=="M5_XAU":
    c=dict(Id="CP213B_M5_XAU",Mode="off",Year=a.start,EndYear=a.end,Seed=b["Seed"],EarlyMask=7,EarlyThreshold=1000)
else:
    c=dict(b,Id="CP213B_CP136_GEOMETRY",Year=a.start,EndYear=a.end,EarlyMask=7)
with a.output.open("x") as f: json.dump([c],f,indent=2);f.write("\n")
print("PROFILE",hashlib.sha256(a.output.read_bytes()).hexdigest())
