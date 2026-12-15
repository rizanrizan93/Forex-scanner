#!/usr/bin/env python3
"""Synthetic-only integration test: native account initialization, orders and cash ledger.
Deliberately manufactured prices and seed signal; NEVER a historical performance result.
"""
import argparse,datetime as d,pathlib as p,csv,struct,json,os,subprocess,gzip,hashlib
from build_f4_cohort_book import marks
ap=argparse.ArgumentParser();ap.add_argument("--f4b",type=p.Path,required=True);ap.add_argument("--f4c",type=p.Path,required=True);ap.add_argument("--out",type=p.Path,required=True);a=ap.parse_args()
base=a.out.resolve();base.mkdir(exist_ok=False,parents=True);(base/"seed").mkdir()
start=d.datetime(2023,1,2,tzinfo=d.timezone.utc);birth=d.datetime(2023,1,1,tzinfo=d.timezone.utc);n=3*1440
for name in ("xau","eur","btc"):
 with (base/(name+".csv")).open("w") as f:
  w=csv.writer(f);w.writerow(["at","open","high","low","close"]+(["spread","roll","buy","sell"] if name=="xau" else []))
  for i in range(n):
   t=start+d.timedelta(minutes=i);v={"xau":1800.,"eur":1.05,"btc":16000.}[name]
   if name=="eur" and i>=8*60+10:v+=.001
   q={"xau":.05,"eur":.00001,"btc":1}[name]
   w.writerow([t.isoformat(),v,v+q,v-q,v]+([.1,0,1,1] if name=="xau" else []))
(base/"macro.json").write_text("[]")
signal=start+d.timedelta(hours=8)
(base/"seed/base0_symbol0.bin").write_bytes(struct.pack("<qiiiidd",int(signal.timestamp()/60),0,0,1,1,.0004,1.0499))
profile=[dict(Id="F4C_SMOKE",Mode="off",Year=2023,EndYear=2023,Seed=dict(Base=0,Sl=0,Tp=3,Hold=0,Trend=0,Session=0,Risk=3,Universe=1,Day=0,Threshold=3,SeedOnly=True,HandoffEquity=1e9))]
(base/"profile.json").write_text(json.dumps(profile))
rows=[]
def run(tag,exe,capital,cost,explicit):
 dest=base/tag;dest.mkdir()
 env={k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL","DOTNET_ROOT") if k in os.environ}
 env.update(BTC_INPUT=str(base/"btc.csv"),MACRO_DATA=str(base/"macro.json"),SEED_DATA=str(base/"seed"),RESEARCH_CONFIGS=str(base/"profile.json"),RESEARCH_COST=str(cost),RESEARCH_PATH="B")
 if explicit:env.update(CP220F4_REFERENCE_ONLY="1",CP220F4_SHADOW_CAPITAL=str(capital))
 with (dest/"run.log").open("w") as f:
  subprocess.run([str(exe.resolve()),str(base/"xau.csv"),str(base/"eur.csv"),str(dest/"output.json"),"annual","2023","2023"],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
 receipt=dest/f"F4C_SMOKE_B_cost{cost}.json.gz"
 with gzip.open(receipt,"rt") as f:j=json.load(f)
 s=j["Summary"]
 assert s["TotalContributions"]==capital and j["Annual"][0]["Start"]==capital and j["AdaptiveAudit"]["InitialCash"]==capital
 assert s["Baskets"]==1 and s["OpenPositions"]==s["ErrorCount"]==s["TerminalForcedCloses"]==0
 assert abs(capital+sum(x["NetProfit"] for x in j["OrderLedger"])-s["EndingBalance"])<1e-6
 cutoff=d.datetime.fromisoformat(s["ActualCutoff"].replace("Z","+00:00"))
 if cutoff.tzinfo is None:cutoff=cutoff.replace(tzinfo=d.timezone.utc)
 book,rejected=marks(j,birth,capital,cost,cutoff)
 rows.append({"tag":tag,"capital":capital,"cost":cost,"volume":j["OrderLedger"][0]["VolumeInUnits"],"balance":s["EndingBalance"],"dd":s["MaxEquityDDPct"],"marks":len(book),"ledger_residual":abs(capital+sum(x["NetProfit"] for x in j["OrderLedger"])-s["EndingBalance"]),"receipt_sha256":hashlib.sha256(receipt.read_bytes()).hexdigest()})
 return j
for capital in (50,100,500):
 for cost in (1,2):run(f"shadow_{capital}_{cost}",a.f4c,capital,cost,True)
fields=["Summary","Ledger","OrderLedger","CashLedger","EquityCurve","Annual","Monthly","AdaptiveAudit","SeedAudit","Diagnostics"]
for cost in (1,2):
 x=run(f"f4b_default_{cost}",a.f4b,100,cost,False);y=run(f"f4c_default_{cost}",a.f4c,100,cost,False)
 assert all(x[k]==y[k] for k in fields)
for cost in (1,2):
 v=[r["volume"] for r in rows if r["tag"].startswith("shadow_") and r["cost"]==cost];assert v[0]<v[1]<v[2]
report={"scope":"SYNTHETIC_ONLY_NOT_HISTORICAL_REPLAY","native_runs":len(rows),"default_parity_fields":len(fields)*2,"rows":rows}
(base/"result.json").write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report))
