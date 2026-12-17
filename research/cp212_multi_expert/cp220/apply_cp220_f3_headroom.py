#!/usr/bin/env python3
"""Research portfolio stop-risk headroom using the observed shared-wallet equity peak."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "native_replay"
path = root.parent / "source/PortfolioHost.cs"
source = path.read_text()


def edit(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f"Expected one source anchor, found {source.count(old)}: {old}")
    source = source.replace(old, new)


edit('    static bool ResearchDDEnabled => Environment.GetEnvironmentVariable("RESEARCH_ADMISSION_DD_GUARD")=="1";',
     '''    static bool ResearchDDEnabled => Environment.GetEnvironmentVariable("RESEARCH_ADMISSION_DD_GUARD")=="1";
    readonly bool researchHeadroomEnabled=Environment.GetEnvironmentVariable("RESEARCH_CP220_F3_DD_HEADROOM")=="1";
    long researchHeadroomChecks;
    // The reservation includes open and pending risk in CapQuantity/CapBtc.
    // Admit only risk that fits above the current 60% drawdown boundary.
    static double HeadroomBudget(double reference,double peak,double nominal){
        if(!double.IsFinite(reference)||!double.IsFinite(peak)||!double.IsFinite(nominal)
           ||reference<=0||peak<=0||nominal<=0)return 0;
        return Math.Min(nominal,Math.Max(0,reference-Math.BitIncrement(peak*.4)));
    }
    double ResearchHeadroomRisk(double reference,double nominal){
        if(!researchHeadroomEnabled)return nominal;
        double budget=HeadroomBudget(reference,Math.Max(researchPeak,Account.Equity),nominal);
        if(budget<nominal)researchHeadroomChecks++;
        return budget;
    }
    internal static void ResearchHeadroomSelfTest(){
        static void Check(bool ok,string label){
            if(!ok)throw new InvalidOperationException("F3_HEADROOM "+label);
            Console.WriteLine("PASS "+label);
        }
        Check(HeadroomBudget(100,100,20.75)==20.75,"unconstrained nominal risk");
        Check(Math.Abs(HeadroomBudget(43,100,8)-3)<1e-10,"projected stop-risk headroom");
        Check(HeadroomBudget(40,100,8)==0,"no new risk at drawdown boundary");
        Check(HeadroomBudget(39,100,8)==0,"no new risk below drawdown boundary");
        Check(HeadroomBudget(70,100,8)==8,"normal admission after recovery");
        Check(HeadroomBudget(double.NaN,100,8)==0,"invalid wallet rejected");
    }''')
edit("        return nominal;\n    }\n    double ResearchAdmissionMargin",
     "        return ResearchHeadroomRisk(reference,nominal);\n    }\n    double ResearchAdmissionMargin")
edit("ReducedChecks=researchReducedChecks};",
     "ReducedChecks=researchReducedChecks,HeadroomEnabled=researchHeadroomEnabled,HeadroomChecks=researchHeadroomChecks};")
path.write_text(source)
entry = root / "Replay.cs"
source = entry.read_text()
edit('if(args.Length==1&&args[0]=="--early-risk-selftest")',
     'if(args.Length==1&&args[0]=="--cp220-f3-headroom-selftest"){Rizan.Portfolio.RizanPortfolio.ResearchHeadroomSelfTest();return;}\n'
     'if(args.Length==1&&args[0]=="--early-risk-selftest")')
entry.write_text(source)
print("F3 portfolio drawdown headroom applied")
