#!/usr/bin/env python3
"""Allow independent native G-only shadow cohorts, opt-in. No scoring change.
Base I/X/M cohorts stay intact. G-only cohorts never enter legacy CohortBest.
Cross-wallet requires genuine paired normal/stress streams at common prior dates.
"""
import argparse
from pathlib import Path

def apply(root):
    p=root/"native_replay/Cp220GrowthSelector.cs"
    s=p.read_text()
    def edit(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError(f"anchor: {a[:160]}")
        s=s.replace(a,b,1)
    edit(' static bool GrowthAllEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL")=="1";',
         ''' static bool GrowthAllEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL")=="1";
 static bool IndependentGEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_INDEPENDENT_G")=="1";
 static bool ValidCohort(Dictionary<string,Mark[]> modes,bool independentG)=>
   new[]{"I","X","M"}.All(modes.ContainsKey)&&modes.Count==(modes.ContainsKey("G")?4:3)
   ||independentG&&modes.Count==1&&modes.ContainsKey("G");''')
    edit('  if(GrowthAllEnabled&&!CrossWalletEnabled)throw new Exception("CP220F4H_REQUIRES_CROSS_WALLET");',
         '''  if(IndependentGEnabled&&!GrowthAllEnabled)throw new Exception("CP220F4M_REQUIRES_GROWTH_ALL");
  if(GrowthAllEnabled&&!CrossWalletEnabled)throw new Exception("CP220F4H_REQUIRES_CROSS_WALLET");''')
    edit('if(!new[]{"I","X","M"}.All(modes.ContainsKey)||modes.Count!=(modes.ContainsKey("G")?4:3))throw new Exception("CP220F4_COHORT_BASE_DONORS");',
         'if(!ValidCohort(modes,IndependentGEnabled))throw new Exception("CP220F4_COHORT_BASE_DONORS");')
    edit('    var pair=Scores(book.Value,at,wallet,new[]{current,donor});',
         '''    if(!book.Value.ContainsKey(current)||!book.Value.ContainsKey(donor))continue;
    var pair=Scores(book.Value,at,wallet,new[]{current,donor});''')
    edit('CoverageAuditEnabled,GrowthPairReasons=growthPairReasons,',
         'IndependentGEnabled,CoverageAuditEnabled,GrowthPairReasons=growthPairReasons,')
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");','''  var soloG=new Dictionary<string,Mark[]>{{"G",Scale4(100,.006)}};
  T(!ValidCohort(soloG,false)&&ValidCohort(soloG,true),"F4M independent G strictly opt-in");
  var noBase=new Dictionary<string,Dictionary<string,Mark[]>>{{"base",Book4(100,0)},{"solo",soloG}};
  T(CohortBest(noBase,t,100,"I",true).Mode=="I","F4M G-only skipped by legacy cohort selector");
  var soloSaved=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL","1");
   T(CrossWalletBest(noBase,t,100,"I",true,new HashSet<string>{"I","X","M"}).Mode=="G","F4M native independent G accessible");
   T(CrossWalletBest(noBase,t,100,"I",false,new HashSet<string>{"I","X","M"}).Mode=="I","F4M BTC readiness preserved");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CP220F4_GROWTH_ALL",soloSaved);}
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    p.write_text(s)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    apply(p.parse_args().source)
