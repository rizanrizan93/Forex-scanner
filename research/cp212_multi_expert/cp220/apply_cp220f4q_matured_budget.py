#!/usr/bin/env python3
"""F4Q isolated, opt-in carry of unused matured stage budget within SAME basket.
No transfer between instruments; no borrowing from future stages; first stage
unchanged; all existing overall risk, actual-fill, margin and volume checks
remain mandatory. Research-only. Apply after F4P.
"""
import argparse
from pathlib import Path

def apply(root):
    helper=root/"source/ResearchMaturedBudget.cs"
    if helper.exists():raise ValueError("already applied")
    helper.write_text(r'''#if REPLAY
using System;
using System.Linq;
namespace Rizan.Portfolio;
internal static class ResearchMaturedBudget {
 internal static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_MATURED_BUDGET")=="1";
 internal static double Base(int stage,int stages,double first,double remaining,double power)=>
  stage==0?first:remaining*Math.Pow(stage+1,power)/Enumerable.Range(1,stages-1).Sum(k=>Math.Pow(k+1,power));
 internal static double Allocation(int stage,int stages,double first,double remaining,double power,double[] spent){
  double own=Base(stage,stages,first,remaining,power);
  if(!Enabled||stage<=0||stage>=stages||spent==null||spent.Length<stages)return own;
  if(!double.IsFinite(first)||!double.IsFinite(remaining)||first<0||remaining<0||!double.IsFinite(power)||spent.Any(x=>!double.IsFinite(x)||x<0))return own;
  double matured=0,priorUsed=0;
  for(int i=0;i<stage;i++){matured+=Base(i,stages,first,remaining,power);priorUsed+=spent[i];}
  // No future stage budget; no recycling previously used (even if closed) risk.
  return Math.Min(first+remaining,own+Math.Max(0,matured-priorUsed));
 }
 internal static void SelfTest(){
  var saved=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_MATURED_BUDGET");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_MATURED_BUDGET","1");
   double[] s={4,0,0};
   if(Allocation(0,3,4,10,0,s)!=4||Allocation(1,3,4,10,0,s)!=5||Allocation(2,3,4,10,0,s)!=10)throw new Exception("F4Q mature-only");
   s[1]=5;if(Allocation(2,3,4,10,0,s)!=5)throw new Exception("F4Q no double spend");
   s[1]=3;if(Allocation(2,3,4,10,0,s)!=7)throw new Exception("F4Q residual");
   s[0]=2;if(Allocation(1,3,4,10,0,s)!=7||Allocation(2,3,4,10,0,s)!=9)throw new Exception("F4Q prior partial");
   // Perturb later-stage spent: must not affect earlier-stage allocation.
   s[2]=100;if(Allocation(1,3,4,10,0,s)!=7)throw new Exception("F4Q future spent");
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_MATURED_BUDGET","0");
   if(Allocation(2,3,4,10,0,s)!=5)throw new Exception("F4Q disabled parity");
   Console.WriteLine("F4Q PASS 7 matured-budget fixtures");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CP220F4_MATURED_BUDGET",saved);}
 }
}
#endif
''')
    def edit(rel,a,b):
        p=root/rel;s=p.read_text()
        if s.count(a)!=1:raise ValueError(f"{rel}: expected one anchor {a[:120]}")
        p.write_text(s.replace(a,b,1))
    for sym in ("xau","eur"):
        edit(f"source/{sym}/FrozenCore.cs",
         "public static double StageAllocation(FrozenContract c,Basket b,int stage) => stage==0 ? b.InitialRiskAllocation :\n        b.RemainingStageBudget*Math.Pow(stage+1,c.WeightPower)/Enumerable.Range(1,c.Stages-1).Sum(k=>Math.Pow(k+1,c.WeightPower));",
         """public static double StageAllocation(FrozenContract c,Basket b,int stage) {
#if REPLAY
        if(ResearchMaturedBudget.Enabled)return ResearchMaturedBudget.Allocation(stage,c.Stages,b.InitialRiskAllocation,b.RemainingStageBudget,c.WeightPower,b.StageRisk);
#endif
        return stage==0 ? b.InitialRiskAllocation :
        b.RemainingStageBudget*Math.Pow(stage+1,c.WeightPower)/Enumerable.Range(1,c.Stages-1).Sum(k=>Math.Pow(k+1,c.WeightPower));
    }""")
        c="ExecutionContract" if sym=="xau" else "Contract"
        edit(f"source/{sym}/RizanRobot.cs",
         "if(stage>0)wanted=RP.SafeQuantity(wanted);b.QueueStage=stage;",
         f"""#if REPLAY
        if(ResearchMaturedBudget.Enabled&&stage>0){{
            var c={c};
            double own=ResearchMaturedBudget.Base(stage,c.Stages,b.InitialRiskAllocation,b.RemainingStageBudget,c.WeightPower);
            double matured=FrozenCore.StageAllocation(c,b,stage);
            if(matured>own+1e-8)ResearchOpportunityAudit.Count(Contract.Symbol,wanted>0?"MATURED_STAGE_HAS_VOLUME":"MATURED_STAGE_NO_VOLUME",Account.Balance);
        }}
#endif
        if(stage>0)wanted=RP.SafeQuantity(wanted);b.QueueStage=stage;""")
    edit("native_replay/Replay.cs",
      'if(args.Length==1&&args[0]=="--cp220f4p-selftest")',
      'if(args.Length==1&&args[0]=="--cp220f4q-selftest"){ResearchMaturedBudget.SelfTest();return;}\nif(args.Length==1&&args[0]=="--cp220f4p-selftest")')
    edit("source/ResearchOpportunityAudit.cs",
      'new{Enabled,GridFix,GridRepairs=gridRepairs,',
      'new{Enabled,GridFix,MaturedBudgetEnabled=ResearchMaturedBudget.Enabled,GridRepairs=gridRepairs,')

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);apply(p.parse_args().source)
