#!/usr/bin/env python3
"""F4K: restrict the pre-existing F4F risk hurdle to admission of G.
Never apply the rejected global F4F policy to I/X/M switches. No change to
execution geometry. Paired native pilot and independent holdouts required.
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
    edit(' static bool RetainProductiveG=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_RETAIN_G")=="1";',
         ''' static bool RetainProductiveG=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_RETAIN_G")=="1";
 static bool GEntryRiskEdge=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_G_ENTRY_RISK")=="1";
 static bool ApplyRiskEdge(string next,bool global,bool selective)=>global||selective&&next=="G";''')
    edit('  if(RetainProductiveG&&(!Enabled||!GrowthAllEnabled||!BootstrapG||FixedGrowthAll))',
         '''  if(GEntryRiskEdge&&(!RetainProductiveG||RiskEdgeEnabled))throw new Exception("CP220F4K_REQUIRES_RETENTION_WITH_GLOBAL_RISK_OFF");
  if(RetainProductiveG&&(!Enabled||!GrowthAllEnabled||!BootstrapG||FixedGrowthAll))''')
    a='RequiredSwitchEdge(active.DD,s.DD,RiskEdgeEnabled)'
    if s.count(a)!=2: raise ValueError("expected both paired hurdles")
    s=s.replace(a,'RequiredSwitchEdge(active.DD,s.DD,ApplyRiskEdge(s.Mode,RiskEdgeEnabled,GEntryRiskEdge))')
    edit('BootstrapG,RetainProductiveG,','BootstrapG,RetainProductiveG,GEntryRiskEdge,')
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");','''  T(ApplyRiskEdge("G",false,true),"F4K selective G admission risk");
  T(!ApplyRiskEdge("X",false,true)&&!ApplyRiskEdge("I",false,true)&&!ApplyRiskEdge("M",false,true),"F4K existing donors unchanged");
  T(!ApplyRiskEdge("G",false,false),"F4K disabled preserves baseline");
  var savedEntry=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_G_ENTRY_RISK");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_G_ENTRY_RISK","1");
   var entryPair=new[]{
    new Score("M",.30,.28,.06,.05,.115,100,100,t.AddDays(-1),14),
    new Score("G",.50,.367,.24,.14,.304,100,100,t.AddDays(-1),14)
   };
   T(Best("M",entryPair)=="M","F4K rejects insufficient paired edge for higher-risk G");
   entryPair[1]=entryPair[1] with{N=.70,S=.65};
   T(Best("M",entryPair)=="G","F4K admits sufficient paired G edge");
   entryPair[1]=entryPair[1] with{Mode="X",N=.50,S=.367};
   T(Best("M",entryPair)=="X","F4K preserves legacy X hurdle");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CP220F4_G_ENTRY_RISK",savedEntry);}
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    p.write_text(s)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    apply(p.parse_args().source)
