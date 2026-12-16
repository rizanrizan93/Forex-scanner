#!/usr/bin/env python3
"""Add an opt-in paired growth hurdle for higher trailing drawdown."""
import argparse
from pathlib import Path


def apply(root):
    path = root / "native_replay/Cp220GrowthSelector.cs"
    code = path.read_text()

    def edit(old, new):
        nonlocal code
        if code.count(old) != 1:
            raise ValueError(f"expected one selector anchor: {old[:100]}")
        code = code.replace(old, new, 1)

    edit(" static string Best(string current,Score[] a){", ''' static bool RiskEdgeEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_RISK_EDGE")=="1";

 // Scores are paired 28-day log growth. Charge the additional observed
 // peak-to-trough log loss only when the challenger has greater trailing DD.
 // Both horizons remain strictly prior. Never discount the incumbent's edge.
 static double RequiredSwitchEdge(double activeDD,double nextDD,bool riskEdge){
  const double baseline=.025;
  if(!riskEdge||nextDD<=activeDD)return baseline;
  return baseline+Math.Log((1-activeDD)/(1-nextDD));
 }
 static string Best(string current,Score[] a){''')
    edit("s.N>active.N+.025&&s.S>active.S+.025",
         "s.N>active.N+RequiredSwitchEdge(active.DD,s.DD,RiskEdgeEnabled)&&s.S>active.S+RequiredSwitchEdge(active.DD,s.DD,RiskEdgeEnabled)")
    edit("CrossWalletEnabled,\n CrossWalletAttempts=", "CrossWalletEnabled,RiskEdgeEnabled,\n CrossWalletAttempts=")
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");', '''  T(RequiredSwitchEdge(.04,.11,false)==.025,"risk-edge defaults to legacy hurdle");
  T(RequiredSwitchEdge(.11,.04,true)==.025,"risk-edge preserves safer challenger hurdle");
  T(Math.Abs(RequiredSwitchEdge(.04,.11,true)-(.025+Math.Log(.96/.89)))<1e-12,"risk-edge log-loss increment");
  var priorRiskEdge=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_RISK_EDGE");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_RISK_EDGE","1");
   var marginPair=new[]{
    new Score("X",.18,.18,.10,.10,.04,100,100,t.AddDays(-1),14),
    new Score("I",.24,.24,.16,.16,.11,100,100,t.AddDays(-1),14)
   };
   T(Best("X",marginPair)=="X","risk-edge blocks weak higher-risk switch at both costs");
   marginPair[1]=marginPair[1] with{N=.30,S=.245};
   T(Best("X",marginPair)=="X","risk-edge requires both-cost advantage");
   marginPair[1]=marginPair[1] with{N=.33,S=.32};
   T(Best("X",marginPair)=="I","risk-edge permits adequate higher-risk edge");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CP220F4_RISK_EDGE",priorRiskEdge);}
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    path.write_text(code)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
