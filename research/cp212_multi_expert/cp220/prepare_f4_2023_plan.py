#!/usr/bin/env python3
"""Prepare the first F4C pilot using the exact F3 2023 physical price prefix.
No downloads or synthetic data substitution. Abort on missing/hash-mismatched inputs.
2024 uses the SAME prefix as a controlled comparison, not a claim of original 2024 parity.
The predeclared grid is evidence-only; actual adaptive wallet stays $100.
"""
import argparse,copy,json,shutil
from pathlib import Path
from build_f4_cohort_book import sha,require
LOCKS={
 "xau.csv":"71f1b926e217c7b4c88bee6dfe942ea9019aff83696b03c2aea225e656b0df2c",
 "eur.csv":"85562b87aac7eeca4b26e651db97abd6e1bc76f819527845019ac35b6941a6e2",
 "btc.csv":"e03431adc12dd66374cb75ce6ced0589e6bd546d4d13a3d635336f80cf6e472c",
 "market/market_daily.csv":"ac81b64f4c07defe991cc66ad2c69027bf5f5e0cb2c539ac765475bb80036b0e",
 "seed/base40057_symbol0.bin":"28c192950188a8dad1afd8fa92a79e4ca8480c2be1ff0c7985ae3aeaf0d1a875",
 "seed/base40057_symbol1.bin":"9cb102aa76538131d6e447b26cf6d8b1c8c7c67ee6300ed138508b2de5969f28"}
PROFILE="00cf0a1c12a2c0becab7420066f72f15c451cf17e892e486c9bcdac500b60276"
DLL="8a024a742fc1e614168f90c56b218eebb26510d20607337702de71e2f780e666"
REF={"I":{"1":62.81099999999223,"2":62.693000000004254},"X":{"1":103403.97083683622,"2":61266.99603157498},"M":{"1":4649827.329088913,"2":8672.425434174134}}
FLAGS={"RESEARCH_XAU_H2_COMPRESS32":"1","RESEARCH_XAU_H4_SWEEP16":"1","RESEARCH_XAU_H4_TREND24":"1","RESEARCH_BTC_H4_COMPRESS32":"1","RESEARCH_SHADOW_ROUTER":"1","RESEARCH_V3_SHADOW_AUDIT":"0","RESEARCH_ENTRY_MARGIN":"0.40","RESEARCH_NATIVE_BEAR":"off"}
def main(root,profile):
 root=root.resolve();require(root.is_dir(),"missing input root")
 for p,h in LOCKS.items():
  f=root/p;require(f.is_file() and sha(f)==h,"MISSING_OR_HASH_MISMATCH "+p)
 require(profile.is_file() and sha(profile)==PROFILE,"original CP136A profile SHA mismatch")
 require({str(p.relative_to(root)) for p in (root/"seed").rglob("*") if p.is_file()}=={p for p in LOCKS if p.startswith("seed/")},"unexpected seed directory members")
 require({str(p.relative_to(root)) for p in (root/"market").rglob("*") if p.is_file()}=={"market/market_daily.csv"},"unexpected market directory members")
 orig=json.loads(profile.read_text())[0];files=dict(LOCKS)
 def save(rel,data):
  p=root/rel;p.parent.mkdir(parents=True,exist_ok=True)
  if p.exists():require(p.read_bytes()==data,"existing file mismatch "+rel)
  else:p.write_bytes(data)
  files[rel]=sha(p)
 save("f4c_macro_off.json",b"[]\n");save("profiles/original_cp136a.json",profile.read_bytes())
 cohorts=[]
 # First 2023 / 100 cohort must reproduce six donor endpoints before expansion.
 # Select capitals and birth dates BEFORE any new results; no calendar strategy routing.
 for year in (2023,2024):
  profiles={};ids={}
  for mode in ("I","X","M"):
   cfg=copy.deepcopy(orig);pid=f"F4C_{year}_{mode}";cfg.update(Id=pid,Year=year,EndYear=2026)
   if mode=="X":cfg.update(Seed=None,EarlyMask=2,EarlyThreshold=1e100)
   if mode=="M":cfg.update(Seed=None,EarlyMask=5,EarlyThreshold=1000)
   name=f"profiles/{pid}.json";save(name,(json.dumps([cfg],indent=2)+"\n").encode());ids[mode]=pid
   profiles[mode]={"file":name,"env":{"RESEARCH_CAAE_SHADOW":"dir:market"} if mode=="I" else {}}
  for capital in (100,500,2500):
   c={"id":f"Y{year}_C{capital}","birth_utc":f"{year}-01-01T00:00:00Z","capital":capital,"end_year":2026,"cutoff_utc":"2026-10-09T20:59:00Z","inputs":{"xau":"xau.csv","eur":"eur.csv","btc":"btc.csv","macro":"f4c_macro_off.json","seed_dir":"seed"},"common_env":FLAGS,"profiles":profiles,"profile_ids":ids}
   if year==2023 and capital==100:c["expected_reference_balances"]=REF
   cohorts.append(c)
 plan={"schema":"CP220F4C_PLAN_V1","provenance":"ACTUAL_NATIVE_REPLAY","scope":"first controlled pilot; original 2023 donor endpoint control; 2024 same physical price prefix, not certified original 2024 parity","runtime_dll_sha256":DLL,"locked_files":files,"primary_id":"Y2023_C100","cohorts":cohorts}
 p=root/"f4c_pilot_plan.json";raw=(json.dumps(plan,indent=2)+"\n").encode()
 if p.exists():require(p.read_bytes()==raw,"plan already exists and differs")
 else:p.write_bytes(raw)
 print("PLAN",p,"SHA256",sha(p),"arms",6*len(cohorts))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--inputs",type=Path,required=True);p.add_argument("--profile",type=Path,required=True);a=p.parse_args();main(a.inputs,a.profile)
