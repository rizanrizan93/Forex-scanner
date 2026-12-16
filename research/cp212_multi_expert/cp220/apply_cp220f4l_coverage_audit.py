#!/usr/bin/env python3
"""F4L diagnostic-only native G pair coverage telemetry.
No change to scoring, ranking, execution, thresholds, or financial admission.
Apply after F4K. Counts pair scoring attempts, not trades or unique days.
"""
import argparse
from pathlib import Path

def apply(root):
    p=root/"native_replay/Cp220GrowthSelector.cs"
    s=p.read_text()
    def edit(a,b):
        nonlocal s
        if s.count(a)!=1:
            raise ValueError(f"expected one F4K anchor: {a[:140]}")
        s=s.replace(a,b,1)
    edit(' int crossWalletAttempts,crossWalletUsable,crossWalletSwitches;', ''' int crossWalletAttempts,crossWalletUsable,crossWalletSwitches;
 bool CoverageAuditEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_COVERAGE_AUDIT")=="1";
 readonly Dictionary<string,int> growthPairReasons=new();''')
    edit('bool btcReady,IReadOnlySet<string> baseModes){',
         'bool btcReady,IReadOnlySet<string> baseModes,Dictionary<string,int>? audit=null){')
    edit('   if(challenger==incumbent||NeedsBtc(challenger)&&!btcReady)continue;\n   if(baseModes.Contains(incumbent)&&baseModes.Contains(challenger))continue;', '''   if(challenger==incumbent)continue;
   bool gPair=incumbent=="G"||challenger=="G";
   var why=gPair?audit:null;
   string prefix=incumbent+"_"+challenger+"_";
   Count(why,prefix+"CHALLENGER_CONSIDERED");
   if(NeedsBtc(challenger)&&!btcReady){Count(why,prefix+"BTC_UNAVAILABLE");continue;}
   if(baseModes.Contains(incumbent)&&baseModes.Contains(challenger)){Count(why,prefix+"BASE_AUTHORITATIVE");continue;}''')
    edit('     if(!incumbentBook.Value.ContainsKey(incumbent)||!challengerBook.Value.ContainsKey(challenger))continue;', '''     Count(why,prefix+"COHORT_PAIR_ENUMERATED");
     if(!incumbentBook.Value.ContainsKey(incumbent)||!challengerBook.Value.ContainsKey(challenger)){
      Count(why,prefix+"MODE_STREAM_MISSING");continue;
     }''')
    edit('     var scores=Scores(pair,at,wallet,new[]{incumbent,challenger});', '''     var pairReasons=why==null?null:new Dictionary<string,int>();
     var scores=Scores(pair,at,wallet,new[]{incumbent,challenger},pairReasons);
     if(why!=null&&pairReasons!=null)
      foreach(var item in pairReasons){
       string key=prefix+"SCORE_"+item.Key;
       why[key]=why.TryGetValue(key,out var count)?count+item.Value:item.Value;
      }''')
    edit('                                       s.StartS<wallet*.25||s.StartS>wallet*4))continue;', '''                                       s.StartS<wallet*.25||s.StartS>wallet*4)){
      Count(why,prefix+"NO_COMPARABLE_PAIR");continue;
     }
     Count(why,prefix+"COMPARABLE_PAIR");''')
    edit('   if(nearest==null||Best(incumbent,nearest)!=challenger)continue;', '''   if(nearest==null){Count(why,prefix+"NO_NEAREST");continue;}
   Count(why,prefix+"NEAREST_AVAILABLE");
   if(Best(incumbent,nearest)!=challenger){Count(why,prefix+"NEAREST_POLICY_REJECT");continue;}
   Count(why,prefix+"NEAREST_POLICY_PASS");''')
    edit('  return (best.Mode,best.Evidence,best.Pair);', '''  if(incumbent=="G"||best.Mode=="G")Count(audit,incumbent+"_"+best.Mode+"_WINNER");
  return (best.Mode,best.Evidence,best.Pair);''')
    edit('a.Select(s=>s.Mode).ToHashSet(StringComparer.Ordinal));',
         'a.Select(s=>s.Mode).ToHashSet(StringComparer.Ordinal),CoverageAuditEnabled?growthPairReasons:null);')
    edit('CrossWalletAttempts=crossWalletAttempts,CrossWalletUsable=crossWalletUsable,',
         'CoverageAuditEnabled,GrowthPairReasons=growthPairReasons,CrossWalletAttempts=crossWalletAttempts,CrossWalletUsable=crossWalletUsable,')
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");', '''  var coverageSaved=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL","1");
   var covBooks=new Dictionary<string,Dictionary<string,Mark[]>>{
    ["base"]=Book4(100,0),["growth"]=Book4(100,0)
   };
   covBooks["growth"]["G"]=Scale4(100,.006);
   var reasons=new Dictionary<string,int>();
   var plain=CrossWalletBest(covBooks,t,100,"I",true,new HashSet<string>{"I","X","M"});
   var audited=CrossWalletBest(covBooks,t,100,"I",true,new HashSet<string>{"I","X","M"},reasons);
   T(plain.Mode==audited.Mode&&plain.Pair==audited.Pair&&plain.Evidence.SequenceEqual(audited.Evidence),"F4L telemetry financial choice invariant");
   T(reasons.ContainsKey("I_G_MODE_STREAM_MISSING")&&reasons.ContainsKey("I_G_COMPARABLE_PAIR")&&reasons.ContainsKey("I_G_NEAREST_POLICY_PASS"),"F4L separates missing stream from valid G pair");
   reasons.Clear();
   CrossWalletBest(covBooks,t,1,"I",true,new HashSet<string>{"I","X","M"},reasons);
   T(reasons.ContainsKey("I_G_NO_NEAREST")&&reasons.ContainsKey("I_G_SCORE_WALLET_MISMATCH_G"),"F4L exposes capital mismatch");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL",coverageSaved);}
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    p.write_text(s)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    apply(p.parse_args().source)
