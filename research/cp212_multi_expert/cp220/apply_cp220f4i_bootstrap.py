#!/usr/bin/env python3
"""Opt-in startup prior for F4H: G on first idle decision when BTC is ready.
No calendar routing or forced subsequent mode. This is a hypothesis, not a
claim that the startup prior is optimal or independently validated.
"""
import argparse
from pathlib import Path

def apply(root):
    p=root/"native_replay/Cp220GrowthSelector.cs"
    s=p.read_text()
    def edit(a,b):
        nonlocal s
        if s.count(a)!=1: raise ValueError(f"expected one anchor: {a[:120]}")
        s=s.replace(a,b,1)
    edit(' bool FixedGrowthAll=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_FIXED_G")=="1";',
         ''' bool FixedGrowthAll=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_FIXED_G")=="1";
 bool BootstrapG=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_G_BOOTSTRAP")=="1";
 DateTime? BootstrapDecisionAt;
 bool? BootstrapBtcReady;
 string InitialMode="I";
 static string BootstrapChoice(bool enabled,bool btcReady)=>enabled&&btcReady?"G":"I";''')
    edit('  if(FixedGrowthAll&&(!Enabled||!GrowthAllEnabled))',
         '''  if(BootstrapG&&(!Enabled||!GrowthAllEnabled||FixedGrowthAll))throw new Exception("CP220F4I_BOOTSTRAP_REQUIRES_ADAPTIVE_G");
  if(FixedGrowthAll&&(!Enabled||!GrowthAllEnabled))''')
    edit('  if(FixedGrowthAll)Mode="G";','  if(FixedGrowthAll)InitialMode=Mode="G";')
    edit('  if(!Enabled||FixedGrowthAll||!idle||at.Date==lastDay)return;',
         '''  if(!Enabled||FixedGrowthAll||!idle||at.Date==lastDay)return;
  if(BootstrapG&&BootstrapDecisionAt==null){
   BootstrapDecisionAt=at;
   BootstrapBtcReady=btcReady;
   InitialMode=Mode=BootstrapChoice(true,btcReady);
   if(Mode=="G"){lastDay=at.Date;return;}
  }''')
    edit('GrowthAllEnabled,FixedGrowthAll,','GrowthAllEnabled,FixedGrowthAll,BootstrapG,BootstrapDecisionAt,BootstrapBtcReady,InitialMode,')
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");','''  T(BootstrapChoice(true,true)=="G","F4I prior BTC ready");
  T(BootstrapChoice(true,false)=="I","F4I missing BTC retains seed incumbent");
  T(BootstrapChoice(false,true)=="I","F4I disabled preserves incumbent");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    p.write_text(s)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    apply(p.parse_args().source)
