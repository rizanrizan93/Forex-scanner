#!/usr/bin/env python3
"""F4P: replay-only opportunity feasibility telemetry and isolated BTC grid repair.
No fractional broker volume, risk increase, leverage change or donor routing.
The grid repair corrects floating representation at an existing step, not
economic rounding up. Every proposed volume still passes native risk/margin checks.
"""
import argparse
from pathlib import Path

def apply(root):
    def patch(rel, changes):
        p=root/rel;s=p.read_text()
        for a,b in changes:
            if s.count(a)!=1:raise ValueError(f"{rel}: expected one anchor {a[:120]}")
            s=s.replace(a,b,1)
        p.write_text(s)
    p=root/"source/ResearchOpportunityAudit.cs"
    if p.exists():raise ValueError("F4P audit already present")
    p.write_text(r'''#if REPLAY
using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.Portfolio;
internal static class ResearchOpportunityAudit {
 internal static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_OPPORTUNITY_AUDIT")=="1";
 internal static bool GridFix=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_BTC_GRID_FIX")=="1";
 static readonly Dictionary<string,long> counts=new();
 static readonly List<object> samples=new();
 static long gridRepairs;
 internal static void Reset(){counts.Clear();samples.Clear();gridRepairs=0;}
 internal static void Count(string symbol,string kind,double balance){
  if(!Enabled)return;
  string band=balance<100?"LT100":balance<250?"100_249":balance<500?"250_499":balance<1000?"500_999":"GE1000";
  string key=symbol+":"+band+":"+kind;
  counts[key]=counts.GetValueOrDefault(key)+1;
 }
 internal static void Event(string symbol,string kind,DateTime at,double balance,double equity,double requested,double granted,double risk,double riskBudget,double margin,double marginBudget,double free,double requiredFree){
  if(!Enabled)return;
  Count(symbol,kind,balance);
  if(samples.Count>=12000)return;
  double? Finite(double v)=>double.IsFinite(v)?v:null;
  samples.Add(new{Symbol=symbol,Kind=kind,At=at,Balance=Finite(balance),Equity=Finite(equity),Requested=Finite(requested),Granted=Finite(granted),Risk=Finite(risk),RiskBudget=Finite(riskBudget),Margin=Finite(margin),MarginBudget=Finite(marginBudget),Free=Finite(free),RequiredFree=Finite(requiredFree)});
 }
 // ULP tolerance only at an exact integer boundary in binary double.
 // Never promotes a meaningfully sub-minimum request.
 internal static long GridSteps(double units,double step){
  if(!double.IsFinite(units)||!double.IsFinite(step)||units<=0||step<=0)return 0;
  double ratio=units/step;
  if(!double.IsFinite(ratio)||ratio>=long.MaxValue)return 0;
  long lower=(long)Math.Floor(ratio);
  if(!GridFix)return lower;
  double next=lower+1d,ulp=Math.BitIncrement(ratio)-ratio;
  if(next-ratio<=2*ulp&&next*step<=Math.BitIncrement(Math.BitIncrement(units))){
   gridRepairs++;return lower+1;
  }
  return lower;
 }
 internal static object Report()=>new{Enabled,GridFix,GridRepairs=gridRepairs,Counts=counts,Samples=samples,SampleCap=12000,Unit="admission attempts, not unique signals or foregone PnL"};
 internal static void SelfTest(){
  string? saved=Environment.GetEnvironmentVariable("RESEARCH_CP220F4_BTC_GRID_FIX");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_BTC_GRID_FIX","0");
   if(GridSteps(.29,.01)!=28)throw new Exception("F4P legacy grid fixture");
   Environment.SetEnvironmentVariable("RESEARCH_CP220F4_BTC_GRID_FIX","1");
   if(GridSteps(.29,.01)!=29||GridSteps(.58,.01)!=58||GridSteps(.59,.01)!=59||GridSteps(.009999,.01)!=0||GridSteps(.28999,.01)!=28||GridSteps(double.NaN,.01)!=0||GridSteps(1,0)!=0)throw new Exception("F4P grid invariant");
   for(int i=1;i<=10000;i++){
    double q=i*.01;
    if(GridSteps(q,.01)!=i||GridSteps(q-.000001,.01)!=i-1)throw new Exception("F4P grid sweep "+i);
   }
   Console.WriteLine("F4P PASS 10000 exact-grid and sub-grid pairs; invalid inputs; neutral default");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CP220F4_BTC_GRID_FIX",saved);Reset();}
 }
}
#endif
''')
    patch("source/PortfolioHost.cs",[
      ('if(lo<requested)PortfolioBudgetBlocks++;', '''if(lo<requested)PortfolioBudgetBlocks++;
#if REPLAY
        if(ResearchOpportunityAudit.Enabled&&requested>0){
            ResearchOpportunityAudit.Count(caller.Instrument,"SHARED_CAP_ATTEMPT",Account.Balance);
            if(lo<requested){
                int q=lo+1;
                double cost=q*(childUnits*(spread+slip)+fee),reference=Math.Min(Account.Balance,Account.Equity-cost);
                double r=openRisk+otherRisk+q*perChildRisk, m=ReservedMargin()+otherMargin+symbol.GetEstimatedMargin(side==1?TradeType.Buy:TradeType.Sell,q*childUnits);
                double rb=riskBudget(reference),mb=marginBudget(reference),need=otherMargin+symbol.GetEstimatedMargin(side==1?TradeType.Buy:TradeType.Sell,q*childUnits)+cost;
                string kind=lo==0?"SHARED_ZERO":"SHARED_CLIP";
                ResearchOpportunityAudit.Event(caller.Instrument,kind,Server.TimeInUtc,Account.Balance,Account.Equity,requested,lo,r,rb,m,mb,Account.FreeMargin,need);
                if(reference<=0)ResearchOpportunityAudit.Count(caller.Instrument,kind+"_REFERENCE",Account.Balance);
                if(r>rb+1e-8)ResearchOpportunityAudit.Count(caller.Instrument,kind+"_RISK",Account.Balance);
                if(m>mb+1e-8)ResearchOpportunityAudit.Count(caller.Instrument,kind+"_MARGIN",Account.Balance);
                if(Account.FreeMargin<need)ResearchOpportunityAudit.Count(caller.Instrument,kind+"_FREE",Account.Balance);
            }
        }
#endif'''),
      ('units=Math.Min(units,riskAvailable/(value*(distance+price*.0012)));',
       '''#if REPLAY
        double requestedUnits=units;
#endif
        units=Math.Min(units,riskAvailable/(value*(distance+price*.0012)));'''),
      ('long lo=0,hi=(long)Math.Floor(units/sym.VolumeInUnitsStep);',
       '''long lo=0,hi=(long)Math.Floor(units/sym.VolumeInUnitsStep);
#if REPLAY
        if(ResearchOpportunityAudit.GridFix)hi=ResearchOpportunityAudit.GridSteps(units,sym.VolumeInUnitsStep);
#endif'''),
      ('units=lo*sym.VolumeInUnitsStep;\n        return Math.Max(0,units);',
       '''units=lo*sym.VolumeInUnitsStep;
#if REPLAY
        if(ResearchOpportunityAudit.Enabled){
            ResearchOpportunityAudit.Count("BTCUSD","SHARED_CAP_ATTEMPT",Account.Balance);
            if(units+1e-12<requestedUnits){
                double q=units+sym.VolumeInUnitsStep,after=reference-q*costUnit;
                double risk=GuardOpenRisk()+pendingRisk+q*value*(distance+price*.0012);
                double margin=sym.GetEstimatedMargin(side>0?TradeType.Buy:TradeType.Sell,q);
                double totalMargin=ReservedMargin()+pendingMargin+margin,rb=riskBudget(after),mb=marginBudget(after);
                string kind=units<sym.VolumeInUnitsMin?"SHARED_ZERO":"SHARED_CLIP";
                ResearchOpportunityAudit.Event("BTCUSD",kind,Server.TimeInUtc,Account.Balance,Account.Equity,requestedUnits,units,risk,rb,totalMargin,mb,Account.FreeMargin,pendingMargin+margin+q*value*price*.0005);
                if(risk>rb)ResearchOpportunityAudit.Count("BTCUSD",kind+"_RISK",Account.Balance);
                if(totalMargin>mb||margin>marginAvailable)ResearchOpportunityAudit.Count("BTCUSD",kind+"_MARGIN",Account.Balance);
                if(margin+q*value*price*.0005>reference*(side>0?.95:.30))ResearchOpportunityAudit.Count("BTCUSD",kind+"_SIDE_CAP",Account.Balance);
                if(margin+q*value*price*.0005>Account.FreeMargin-pendingMargin)ResearchOpportunityAudit.Count("BTCUSD",kind+"_FREE",Account.Balance);
            }
        }
#endif
        return Math.Max(0,units);''')])
    for sym in ("xau","eur"):
        patch(f"source/{sym}/RizanRobot.cs",[
          ('if(b==null){_status="NO_INTEGER_CHILD_WITHIN_BUDGET";return;}',
           '''#if REPLAY
        ResearchOpportunityAudit.Count(Contract.Symbol,b==null?"PREPARE_NO_CHILD":"PREPARE_ACCEPT",Account.Balance);
#endif
        if(b==null){_status="NO_INTEGER_CHILD_WITHIN_BUDGET";return;}'''),
          ('if(quantity<1||volume<Symbol.VolumeInUnitsMin||Math.Abs(Symbol.NormalizeVolumeInUnits(volume,RoundingMode.Down)-volume)>1e-8){CancelQueue();_status="NO_BATCH_VOLUME_WITHIN_BUDGET";return;}',
           '''if(quantity<1||volume<Symbol.VolumeInUnitsMin||Math.Abs(Symbol.NormalizeVolumeInUnits(volume,RoundingMode.Down)-volume)>1e-8){
#if REPLAY
            ResearchOpportunityAudit.Count(Contract.Symbol,first?"QUEUE_FIRST_NO_VOLUME":"QUEUE_ADD_NO_VOLUME",Account.Balance);
#endif
            CancelQueue();_status="NO_BATCH_VOLUME_WITHIN_BUDGET";return;}''')])
    patch("source/BtcEngine.cs",[
      ('double units=Symbol.NormalizeVolumeInUnits(btc/valuePerUnit,RoundingMode.Down);\n        if(units<Symbol.VolumeInUnitsMin||units*valuePerUnit<.01)return true;',
       '''double units=Symbol.NormalizeVolumeInUnits(btc/valuePerUnit,RoundingMode.Down);
#if REPLAY
        if(ResearchOpportunityAudit.GridFix)units=ResearchOpportunityAudit.GridSteps(btc/valuePerUnit,Symbol.VolumeInUnitsStep)*Symbol.VolumeInUnitsStep;
        ResearchOpportunityAudit.Count("BTCUSD",units<Symbol.VolumeInUnitsMin||units*valuePerUnit<.01?"PREPARE_NO_CHILD":"PREPARE_ACCEPT",Account.Balance);
#endif
        if(units<Symbol.VolumeInUnitsMin||units*valuePerUnit<.01)return true;'''),
      ('double units=Math.Min(100/value,available/(value*(dist+.0012*fill)));units=Symbol.NormalizeVolumeInUnits(units,RoundingMode.Down);',
       '''double units=Math.Min(100/value,available/(value*(dist+.0012*fill)));
#if REPLAY
        if(ResearchOpportunityAudit.GridFix)units=ResearchOpportunityAudit.GridSteps(units,Symbol.VolumeInUnitsStep)*Symbol.VolumeInUnitsStep;
        else
#endif
        units=Symbol.NormalizeVolumeInUnits(units,RoundingMode.Down);''')])
    patch("native_replay/Replay.cs",[
       ('Cp220Execution.Reset();','Cp220Execution.Reset();ResearchOpportunityAudit.Reset();'),
       ('return new{Diagnostics=diagnostics.Result(),','return new{OpportunityAudit=ResearchOpportunityAudit.Report(),Diagnostics=diagnostics.Result(),'),
       ('if(args.Length==1&&args[0]=="--cp220f-selftest")','if(args.Length==1&&args[0]=="--cp220f4p-selftest"){ResearchOpportunityAudit.SelfTest();return;}\nif(args.Length==1&&args[0]=="--cp220f-selftest")')])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);apply(p.parse_args().source)
