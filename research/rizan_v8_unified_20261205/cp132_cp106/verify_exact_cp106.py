"""Fail closed: exact frozen CP106 reproduction requires all eight pinned components."""
import argparse,hashlib,json,pathlib,sys
EXPECTED={
 "profile.json":"0015964d394fbded50e37ffb064d842681a6fa2b4488180fbeb793e482a797a9",
 "runtime/NovemberReplay.dll":"6d7d0d6ace66a384c2854377490bf113ccca71f711a599db876503f83e0d6f0a",
 "seed/base40057_symbol0.bin":"44ebab1f775994820a955f2b7ea4b798231a6dd99a55b34240e6ff806f8a509f",
 "seed/base40057_symbol1.bin":"47777b568d1a13ce57fc2c8b5f1107edc28e0f56e0b25fbee4b91db094edea1d",
 "seed/gate_D1_756.txt":"1095ff66f86aa650e27004ebe50ef9ec5ff651788099b159d8d4e866bbd0474f",
 "inputs/xau_2012_2026.csv":"defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7",
 "inputs/eur_2012_2026.csv":"710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5",
 "inputs/BTCUSD_M1.csv":"9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51"
}
def verify(root):
 result={}
 for name,expected in EXPECTED.items():
  p=root/name
  if not p.is_file():result[name]={"status":"MISSING","expected":expected};continue
  with p.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
  result[name]={"status":"EXACT" if actual==expected else "MISMATCH","expected":expected,"actual":actual}
 return result
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("root",type=pathlib.Path);a=p.parse_args();r=verify(a.root)
 print(json.dumps(r,indent=2));sys.exit(0 if all(v["status"]=="EXACT" for v in r.values()) else 2)
