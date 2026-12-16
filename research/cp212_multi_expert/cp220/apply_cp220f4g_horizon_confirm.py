#!/usr/bin/env python3
"""Opt-in causal 28-day confirmation of the existing paired growth edge.

Applied after F4F. Does not change donor signals, leverage, lot sizing, margin,
the original 14/28/84 growth weights, or the 60% trailing DD guard.
Run independently with F4F risk-edge OFF; combined policy is a separate arm.
"""
import argparse
from pathlib import Path


def apply(root):
    path = root / "native_replay/Cp220GrowthSelector.cs"
    source = path.read_text()

    def edit(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"expected one F4F anchor: {old[:100]}")
        source = source.replace(old, new, 1)

    # Mid-horizon data is strictly internal to the score. Keep the legacy
    # serialized switch schema unchanged when the candidate is disabled.
    edit("DateTime Known,int Observations);",
         "DateTime Known,int Observations,"
         "[property: System.Text.Json.Serialization.JsonIgnore] double? MidN=null,"
         "[property: System.Text.Json.Serialization.JsonIgnore] double? MidS=null);")
    edit("   output.Add(new(donors[d],ScoreAt(false),ScoreAt(true),Math.Log(z.N/f.N),Math.Log(z.S/f.S),dd,f.N,f.S,z.At,e-fast));",
         """   double? MidGrowth(bool stress)=>mid<0?null:
     28/Math.Max(1,(common[e]-common[mid]).TotalDays)*
     Math.Log((stress?z.S:z.N)/(stress?a[common[mid]].S:a[common[mid]].N));
   output.Add(new(donors[d],ScoreAt(false),ScoreAt(true),Math.Log(z.N/f.N),Math.Log(z.S/f.S),dd,f.N,f.S,z.At,e-fast,MidGrowth(false),MidGrowth(true)));""")
    edit(" static string Best(string current,Score[] a){", """ static bool HorizonConfirmEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_HORIZON_CONFIRM")=="1";
 // Same prior common-date 28d anchor, not a new calibrated threshold.
 // When neither score has a mid anchor, preserve the existing cold-start path.
 static bool HorizonConfirmed(Score active,Score next,bool enabled){
  if(!enabled)return true;
  if(active.MidN==null&&active.MidS==null&&next.MidN==null&&next.MidS==null)return true;
  return active.MidN.HasValue&&active.MidS.HasValue&&next.MidN.HasValue&&next.MidS.HasValue&&
   double.IsFinite(active.MidN.Value)&&double.IsFinite(active.MidS.Value)&&
   double.IsFinite(next.MidN.Value)&&double.IsFinite(next.MidS.Value)&&
   next.MidN.Value>active.MidN.Value&&next.MidS.Value>active.MidS.Value;
 }
 static string Best(string current,Score[] a){""")
    edit("s.DD<.60&&s.N>active.N+RequiredSwitchEdge",
         "s.DD<.60&&HorizonConfirmed(active,s,HorizonConfirmEnabled)&&s.N>active.N+RequiredSwitchEdge")
    edit("CrossWalletEnabled,RiskEdgeEnabled,", "CrossWalletEnabled,RiskEdgeEnabled,HorizonConfirmEnabled,")
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");', '''  var horizonBase=new Score("I",.10,.10,.05,.05,.04,100,100,t.AddDays(-1),14,.08,.08);
  var horizonFast=new Score("X",.20,.20,.12,.12,.10,100,100,t.AddDays(-1),14,.04,.09);
  T(HorizonConfirmed(horizonBase,horizonFast,false),"horizon-confirm disabled preserves legacy");
  T(!HorizonConfirmed(horizonBase,horizonFast,true),"horizon-confirm blocks normal mid disagreement");
  T(!HorizonConfirmed(horizonBase,horizonFast with{MidN=.09,MidS=.04},true),"horizon-confirm blocks stress mid disagreement");
  T(HorizonConfirmed(horizonBase,horizonFast with{MidN=.09,MidS=.09},true),"horizon-confirm accepts paired mid advantage");
  T(HorizonConfirmed(horizonBase with{MidN=null,MidS=null},horizonFast with{MidN=null,MidS=null},true),"horizon-confirm preserves cold start without mid anchor");
  T(!HorizonConfirmed(horizonBase,horizonFast with{MidN=null,MidS=null},true),"horizon-confirm rejects inconsistent mid evidence");
  T(!System.Text.Json.JsonSerializer.Serialize(horizonBase).Contains("MidN"),"horizon-confirm legacy score receipt schema");
  var savedHorizon=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_HORIZON_CONFIRM");
  var savedRisk=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_RISK_EDGE");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_HORIZON_CONFIRM","1");
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_RISK_EDGE","0");
   T(Best("I",new[]{horizonBase,horizonFast})=="I","horizon-confirm integrated selector blocks conflicting mid");
   T(Best("I",new[]{horizonBase,horizonFast with{MidN=.09,MidS=.09}})=="X","horizon-confirm integrated selector permits aligned growth");
  }finally{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_HORIZON_CONFIRM",savedHorizon);
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_RISK_EDGE",savedRisk);
  }
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    path.write_text(source)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
