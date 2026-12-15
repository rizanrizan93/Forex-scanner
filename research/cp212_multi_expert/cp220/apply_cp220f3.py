#!/usr/bin/env python3
"""CP220F3: F2 plus native feed completeness for new M5 expert admission.
No calendar conditions; M5 cannot be chosen as a complete three-instrument donor
if the BTC feed has no previously observed bar or has gone stale."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(file,a,b):
 p=root/file;s=p.read_text();assert s.count(a)==1,(file,a,s.count(a));p.write_text(s.replace(a,b))
edit("native_replay/Cp220GrowthSelector.cs"," public void Advance(DateTime at,double wallet,bool idle){",''' static Score[] Available(Score[] rows,string current,bool btcReady)=>rows.Where(r=>r.Mode!="M"||current=="M"||btcReady).ToArray();
 public void Advance(DateTime at,double wallet,bool idle,bool btcReady){''')
edit("native_replay/Cp220GrowthSelector.cs","var a=Scores(streams,at.Date,wallet);","var a=Available(Scores(streams,at.Date,wallet),Mode,btcReady);")
edit("native_replay/Cp220GrowthSelector.cs",'Console.WriteLine("CP220F PASS "+c+" fixtures");','''T(Best("I",Available(b,"I",false))=="X","incomplete BTC donor cannot be admitted");
  T(Best("I",Available(b,"I",true))=="M","available M5 donor retained");
  T(Available(b,"M",false).Any(s=>s.Mode=="M"),"no forced switch during BTC feed outage");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
edit("native_replay/Replay.cs","growthSelector.Advance(at,wallet,idle);",'''int prior=bd.Lower(at)-1;
  bool btcReady=prior>=0&&bd.Rows[prior].At>=at.AddDays(-4);
  growthSelector.Advance(at,wallet,idle,btcReady);''')
edit("native_replay/Cp220GrowthSelector.cs",'MatchAll=Environment.GetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL")=="1",Hash=hash,','MatchAll=Environment.GetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL")=="1",RequiresPriorBtcForNewM=true,Hash=hash,')
print("CP220F3 prior-native-BTC admission readiness applied")
