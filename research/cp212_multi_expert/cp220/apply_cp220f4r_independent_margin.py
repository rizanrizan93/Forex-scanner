#!/usr/bin/env python3
"""F4R isolated research: independent hard margin cap and risk cap.
Removes only redundant drawdown-dependent *margin* scaling, never increases
SharedRiskBudget. Entry fraction remains .40 (experiment lock), post-fill .50.
This changes effective margin admission; both-cost financial qualification required.
Apply after F4Q, with grid and matured budget disabled for isolated pilot.
"""
import argparse
from pathlib import Path

def apply(root):
    def edit(rel,a,b):
        p=root/rel;s=p.read_text()
        if s.count(a)!=1:raise ValueError(f"{rel}: {a[:120]}")
        p.write_text(s.replace(a,b,1))
    edit("source/PortfolioHost.cs",
      '        double nominal=reference*PortfolioRiskPercent/100;\n        return MacroDirection.SmallPhase',
      '''#if REPLAY
        if(ResearchIndependentMargin.Enabled)return ResearchIndependentMargin.HardMargin(reference);
#endif
        double nominal=reference*PortfolioRiskPercent/100;
        return MacroDirection.SmallPhase''')
    p=root/"source/ResearchIndependentMargin.cs"
    if p.exists():raise ValueError("F4R already applied")
    p.write_text(r'''#if REPLAY
using System;
namespace Rizan.Portfolio;
internal static class ResearchIndependentMargin {
 internal static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_INDEPENDENT_MARGIN")=="1";
 internal static double HardMargin(double reference)=>double.IsFinite(reference)&&reference>0?reference*.5:0;
 internal static void SelfTest(){
  if(HardMargin(100)!=50||HardMargin(0)!=0||HardMargin(-1)!=0||HardMargin(double.NaN)!=0||HardMargin(double.PositiveInfinity)!=0||HardMargin(500)!=250)throw new Exception("F4R margin cap");
  Console.WriteLine("F4R PASS hard-margin invalid-reference and 50-percent fixtures");
 }
}
#endif
''')
    edit("source/ResearchOpportunityAudit.cs",'MaturedBudgetEnabled=ResearchMaturedBudget.Enabled,','MaturedBudgetEnabled=ResearchMaturedBudget.Enabled,IndependentMarginEnabled=ResearchIndependentMargin.Enabled,')
    edit("native_replay/Replay.cs",'if(args.Length==1&&args[0]=="--cp220f4q-selftest")',
      'if(args.Length==1&&args[0]=="--cp220f4r-selftest"){ResearchIndependentMargin.SelfTest();return;}\nif(args.Length==1&&args[0]=="--cp220f4q-selftest")')

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);apply(p.parse_args().source)
