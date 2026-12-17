#!/usr/bin/env python3
"""Reproduce exact F3 continuous market inputs from private Library archives.
Python 3.13.5, pandas 2.2.3, NumPy 2.3.5. Never commit resulting CSVs.
The original input hashes remain the authority. No network or broker orders.
"""
from pathlib import Path
import argparse,hashlib,zipfile,gzip,shutil,json,tempfile
import pandas as pd
import numpy as np

ARCHIVES={
 "RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip":"8aede88d0be49ac8f134ad983d00ae67313fca35edd676f903b7d6b6016a3ecb",
 "RIZAN_BTC_RAW_20261113_PART_1.zip":"3f71fc9d81b6fc894321f451f3afd92f6ed6d4910eec4ac7cc79e189ae4afa79",
 "RIZAN_BTC_RAW_20261113_PART_2.zip":"9f3659e3fb82a4cfb8eeb1aed1cb241194c500e4004f44ce652aa0ecc3e62e99"}
EXPECTED={
 "eur.csv":"e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865",
 "xau.csv":"be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e",
 "btc.csv":"1a789e0f8f461addc40bb03adf57eb387d55492816548f28db0160786941caeb",
 "market/market_daily.csv":"ac81b64f4c07defe991cc66ad2c69027bf5f5e0cb2c539ac765475bb80036b0e"}
ROWS={"eur.csv":5499926,"xau.csv":5238193,"btc.csv":4087980,"market/market_daily.csv":4640}
def sha(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def check(p,expected):
 h=sha(p)
 if h!=expected:raise ValueError(f"HASH_MISMATCH {p}: {h} != {expected}")
 return h
def fx(z,out,symbol):
 with z.open("inputs/"+symbol+"_2012_2026.csv") as stream:old=pd.read_csv(stream)
 old.timestamp=pd.to_datetime(old.timestamp,utc=True)
 original=old.timestamp.copy()
 corrected=original.dt.tz_localize(None).dt.tz_localize("Europe/London",ambiguous="raise",nonexistent="raise").dt.tz_convert("UTC")
 if not corrected.is_unique or not corrected.is_monotonic_increasing:raise ValueError("INVALID_CHRONOLOGY")
 if symbol=="xau":
  ix=np.searchsorted(original.astype("int64"),corrected.astype("int64"),side="right")-1
  valid=ix>=0;ix=np.maximum(ix,0)
  for col in ("spread","roll","buy_ok","sell_ok"):
   values=old[col].to_numpy()[ix].copy();values[~valid]=.26 if col=="spread" else 0;old[col]=values
 old.timestamp=corrected
 target=out/(symbol+".csv")
 with target.open("w",newline="") as f:
  for i in range(0,len(old),500000):
   d=old.iloc[i:i+500000].copy()
   d.timestamp=np.char.add(np.char.replace(np.datetime_as_string(d.timestamp.dt.tz_localize(None).to_numpy(dtype="datetime64[s]"),unit="s"),"T"," "),"+00:00")
   d.to_csv(f,index=False,header=i==0)
 if len(old)!=ROWS[target.name]:raise ValueError("FX_ROW_COUNT")
 print("VERIFIED",target.name,len(old),check(target,EXPECTED[target.name]),flush=True)
def btc(archives,out):
 with tempfile.TemporaryDirectory() as td:
  packed=Path(td)/"BTCUSD_M1.csv.gz"
  with packed.open("wb") as g:
   for i in (1,2):
    with zipfile.ZipFile(archives/f"RIZAN_BTC_RAW_20261113_PART_{i}.zip") as z,z.open(f"BTCUSD_M1.csv.gz.part{i}") as f:shutil.copyfileobj(f,g)
  check(packed,"cb2742468de731d3ac785e0ad2bd96d3f419bbbc8cbef1ec7eaefb083b7fd6b4")
  raw=Path(td)/"BTCUSD_M1.csv"
  with gzip.open(packed,"rb") as f,raw.open("wb") as g:shutil.copyfileobj(f,g)
  check(raw,"c217e367a22cab5f157d6d8a38828b9ada249f5a2d0657f20d204fee881c9504")
  target=out/"btc.csv";rows=0
  with raw.open("rb") as f,target.open("wb") as g:
   g.write(next(f))
   for line in f:
    if line[:19]>=b"2026-10-09 21:00:00":break
    g.write(line);rows+=1
  if rows!=ROWS[target.name]:raise ValueError("BTC_ROW_COUNT")
  print("VERIFIED",target.name,rows,check(target,EXPECTED[target.name]),flush=True)
def daily(out):
 d=pd.read_csv(out/"xau.csv",usecols=["timestamp","high","close"],parse_dates=["timestamp"]).set_index("timestamp")
 x=d.resample("1D").agg({"high":"max","close":"last"}).dropna()
 target=out/"market/market_daily.csv";target.parent.mkdir(exist_ok=True)
 # Include the final partial day's row in the archived file. CAAE only consumes
 # a day after its UTC close, so it never observes that partial final day in replay.
 with target.open("w",newline="") as f:
  for t,(h,c) in x.iterrows():f.write(f"{t.value//100+621355968000000000},{h:.17g},{c:.17g}\n")
 if len(x)!=ROWS["market/market_daily.csv"]:raise ValueError("DAILY_ROW_COUNT")
 print("VERIFIED",target,len(x),check(target,EXPECTED["market/market_daily.csv"]),flush=True)
def main():
 p=argparse.ArgumentParser();p.add_argument("--archives",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--verify-only",action="store_true");a=p.parse_args()
 for name,h in ARCHIVES.items():check(a.archives/name,h)
 if not a.verify_only:
  a.output.mkdir(parents=True,exist_ok=False)
  with zipfile.ZipFile(a.archives/"RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip") as z:
   fx(z,a.output,"eur");fx(z,a.output,"xau")
  btc(a.archives,a.output);daily(a.output)
 result={name:{"sha256":check(a.output/name,h),"rows":ROWS[name]} for name,h in EXPECTED.items()}
 print(json.dumps(result,indent=2))
 if not a.verify_only:(a.output/"A4_INPUT_VERIFIED.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
