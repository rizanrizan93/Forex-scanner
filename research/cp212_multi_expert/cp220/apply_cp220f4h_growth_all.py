#!/usr/bin/env python3
"""F4H: optional fourth native mode G, no modifications when disabled.
G permits all growth symbols, leaves I/X/M geometry unchanged. G evidence
is genuine standalone native data, not a scaled M proxy. Research only.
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
    edit(' bool CrossWalletEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_CROSS_WALLET")=="1";',
         ''' bool CrossWalletEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_CROSS_WALLET")=="1";
 static bool GrowthAllEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL")=="1";
 bool FixedGrowthAll=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_FIXED_G")=="1";
 static bool KnownMode(string mode)=>mode is "I" or "X" or "M" || GrowthAllEnabled&&mode=="G";
 static bool NeedsBtc(string mode)=>mode is "M" or "G";''')
    edit('  if(!Enabled)return;','''  if(FixedGrowthAll&&(!Enabled||!GrowthAllEnabled))throw new Exception("CP220F4H_FIXED_G_REQUIRES_ENABLED");
  if(!Enabled)return;
  if(GrowthAllEnabled&&!CrossWalletEnabled)throw new Exception("CP220F4H_REQUIRES_CROSS_WALLET");
  if(FixedGrowthAll)Mode="G";''')
    # Base book remains 3-donor exact, only expanded cohort book accepts G.
    edit('v[3] is not ("I" or "X" or "M")','!KnownMode(v[3])')
    edit('if(modes.Count!=3)throw new Exception("CP220F4_COHORT_THREE_DONORS");',
         '''if(!new[]{"I","X","M"}.All(modes.ContainsKey)||modes.Count!=(modes.ContainsKey("G")?4:3))throw new Exception("CP220F4_COHORT_BASE_DONORS");
    if(modes.ContainsKey("G")&&!GrowthAllEnabled)throw new Exception("CP220F4H_G_DISABLED");''')
    edit('    cohorts.Add(g.Key,modes);\n   }','''    cohorts.Add(g.Key,modes);
   }
   if(GrowthAllEnabled&&!cohorts.Values.Any(x=>x.ContainsKey("G")))throw new Exception("CP220F4H_G_EVIDENCE_REQUIRED");''')
    edit('foreach(string challenger in new[]{"I","X","M"}){',
         'foreach(string challenger in (GrowthAllEnabled?new[]{"I","X","M","G"}:new[]{"I","X","M"})){')
    edit('if(challenger==incumbent||challenger=="M"&&!btcReady)continue;',
         'if(challenger==incumbent||NeedsBtc(challenger)&&!btcReady)continue;')
    edit('     var pair=new Dictionary<string,Mark[]>{',
         '''     if(!incumbentBook.Value.ContainsKey(incumbent)||!challengerBook.Value.ContainsKey(challenger))continue;
     var pair=new Dictionary<string,Mark[]>{''')
    edit('  if(!Enabled||!idle||at.Date==lastDay)return;',
         '  if(!Enabled||FixedGrowthAll||!idle||at.Date==lastDay)return;')
    edit('if(PairwiseEnabled){\n    fallbackAttempts++;','if(PairwiseEnabled&&Mode!="G"){\n    fallbackAttempts++;')
    edit('if(best==Mode&&CohortEnabled){','if(best==Mode&&CohortEnabled&&Mode!="G"){')
    edit('if(best==Mode&&CrossWalletEnabled&&a.Length<3){',
         'if(best==Mode&&CrossWalletEnabled&&(a.Length<3||GrowthAllEnabled)){')
    edit('CrossWalletEnabled,RiskEdgeEnabled,HorizonConfirmEnabled,',
         'CrossWalletEnabled,RiskEdgeEnabled,HorizonConfirmEnabled,GrowthAllEnabled,FixedGrowthAll,')
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");','''  var savedG=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL","1");
   var gbooks=new Dictionary<string,Dictionary<string,Mark[]>>{
    ["base"]=Book4(100,0),
    ["grow"]=Book4(100,0)
   };
   gbooks["grow"]["G"]=Scale4(100,.006);
   T(CrossWalletBest(gbooks,t,100,"I",true,new HashSet<string>{"I","X","M"}).Mode=="G","F4H G evaluated without starving base modes");
   T(CrossWalletBest(gbooks,t,100,"I",false,new HashSet<string>{"I","X","M"}).Mode=="I","F4H G requires prior BTC");
   gbooks["grow"]["G"]=Scale4(100,-.006);
   gbooks["base"]["X"]=Scale4(100,.006);gbooks["grow"]["X"]=gbooks["base"]["X"];
   T(CrossWalletBest(gbooks,t,100,"G",true,new HashSet<string>()).Mode=="X","F4H G can exit to base mode");
   T(CrossWalletBest(gbooks,t,1,"I",true,new HashSet<string>()).Mode=="I","F4H comparable capital mandatory");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL",savedG);}
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    p.write_text(s)
    p=root/"native_replay/Replay.cs";s=p.read_text()
    edit('bool originalGrowth=ActiveMode=="X"?l.IsXau:ActiveMode=="M"?EarlyAllows(l.Symbol):seed.GrowthEnabled&&EarlyAllows(l.Symbol);',
         'bool originalGrowth=ActiveMode=="G"|| (ActiveMode=="X"?l.IsXau:ActiveMode=="M"?EarlyAllows(l.Symbol):seed.GrowthEnabled&&EarlyAllows(l.Symbol));')
    edit('if((ActiveMode=="M"||ActiveMode=="I"&&seed.GrowthEnabled)&&!seed.Active&&EarlyAllows("BTCUSD")',
         'if((ActiveMode=="G"||ActiveMode=="M"||ActiveMode=="I"&&seed.GrowthEnabled)&&!seed.Active&&(ActiveMode=="G"||EarlyAllows("BTCUSD"))')
    p.write_text(s)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    apply(p.parse_args().source)
