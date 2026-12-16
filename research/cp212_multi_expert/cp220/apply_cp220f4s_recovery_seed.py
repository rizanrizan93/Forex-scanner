#!/usr/bin/env python3
"""F4S: opt-in native CP117 recovery seed as a residual opportunity, after G.
No calendar routing, no new signal geometry, no override of original seed risk
or G risk/margin. Only when actual wallet < original seed handoff goal; flat,
no pending growth queues. Native growth has same-clock priority. Research only.
"""
import argparse
from pathlib import Path

def apply(root):
    def edit(rel,a,b):
        p=root/rel;s=p.read_text()
        if s.count(a)!=1:raise ValueError(f"{rel}: expected exactly one anchor {a[:140]}")
        p.write_text(s.replace(a,b,1))
    edit("native_replay/SeedController.cs",
         ' static bool Joint=>Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")=="1";',
         ''' internal static bool RecoveryEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_RECOVERY_SEED")=="1";
 static bool Joint=>Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")=="1"||RecoveryEnabled;
 int recoveryBudgetBlocks,recoveryGoalBlocks,recoveryAdmissions;
 static bool BelowGoal(double wallet,double goal)=>double.IsFinite(wallet)&&double.IsFinite(goal)&&wallet>0&&wallet<goal;
 public static void RecoverySelfTest(){
  if(!BelowGoal(100,2500)||BelowGoal(2500,2500)||BelowGoal(2501,2500)||BelowGoal(0,2500)||BelowGoal(double.NaN,2500))throw new Exception("F4S recovery goal");
  Console.WriteLine("F4S PASS recovery goal fixtures");
 }''')
    edit("native_replay/SeedController.cs",
         '  if(at.Date!=day){day=at.Date;count=0;}',
         '''  if(RecoveryEnabled&&!BelowGoal(Math.Min(host.Account.Balance,host.Account.Equity),Goal)){recoveryGoalBlocks++;return;}
  if(at.Date!=day){day=at.Date;count=0;}''')
    edit("native_replay/SeedController.cs",
         '   if(units<sym.VolumeInUnitsMin){unaffordable++;continue;}',
         '''   if(RecoveryEnabled){
    double allowed=host.CapRecoverySeed(sym,sign,units,perRisk,entryCost,reference);
    if(allowed<sym.VolumeInUnitsMin){recoveryBudgetBlocks++;continue;}
    units=allowed;recoveryAdmissions++;
   }
   if(units<sym.VolumeInUnitsMin){unaffordable++;continue;}''')
    edit("native_replay/SeedController.cs",
         'public object Audit()=>new{Enabled,c,',
         'public object Audit()=>new{Enabled,RecoveryEnabled,RecoveryBudgetBlocks=recoveryBudgetBlocks,RecoveryGoalBlocks=recoveryGoalBlocks,RecoveryAdmissions=recoveryAdmissions,c,')
    edit("source/PortfolioHost.cs",
         '    internal object ResearchAdmissionAudit()=>',
         '''    // Only for an idle, unreserved recovery seed. Down-round on the existing
    // broker volume lattice, then check original shared risk and margin budgets
    // on equity after conservative modeled entry cost.
    internal double CapRecoverySeed(Symbol sym,int side,double requested,double perRisk,double entryCost,double reference){
        if(!ResearchAdmissionOpen()||Positions.Count!=0||!PortfolioReady||!NoForeignExposure()||
           Engines.Any(e=>e.PendingRisk>1e-8||e.PendingMargin>1e-8)||
           !double.IsFinite(requested)||!double.IsFinite(perRisk)||!double.IsFinite(entryCost)||
           !double.IsFinite(reference)||reference<=0||requested<=0||perRisk<=0||entryCost<0||
           !double.IsFinite(sym.VolumeInUnitsStep)||sym.VolumeInUnitsStep<=0)return 0;
        long lo=0,hi=(long)Math.Floor(requested/sym.VolumeInUnitsStep);
        while(lo<hi){
            long mid=lo+(hi-lo+1)/2;
            double q=mid*sym.VolumeInUnitsStep,after=reference-q*entryCost;
            double margin=sym.GetEstimatedMargin(side>0?TradeType.Buy:TradeType.Sell,q);
            if(after>0&&double.IsFinite(margin)&&margin>0&&
               q*perRisk<=ResearchAdmissionRisk(after)&&margin+ReservedMargin()<=ResearchAdmissionMargin(after)&&
               margin+q*entryCost<=Account.FreeMargin)lo=mid;
            else hi=mid-1;
        }
        double result=lo*sym.VolumeInUnitsStep;
        return result>=sym.VolumeInUnitsMin?result:0;
    }
    internal object ResearchAdmissionAudit()=>''')
    edit("native_replay/Replay.cs",
         'seed.Manage(host.Server.TimeInUtc);if(ActiveMode=="I"&&',
         'seed.Manage(host.Server.TimeInUtc);if(!SeedController.RecoveryEnabled&&ActiveMode=="I"&&')
    edit("native_replay/Replay.cs",
         'host.Btc?.Enter(bs,host.Server.TimeInUtc);RecordBtc();',
         '''host.Btc?.Enter(bs,host.Server.TimeInUtc);RecordBtc();
   if(SeedController.RecoveryEnabled&&ActiveMode=="I"&&
      host.Positions.Count==0&&legs.All(l=>!l.Active&&l.Basket==null&&l.Acks.Count==0)&&
      !addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true)
      seed.Enter(at);''')
    edit("native_replay/Replay.cs",
         'if(args.Length==1&&args[0]=="--cp220f4r-selftest")',
         'if(args.Length==1&&args[0]=="--cp220f4s-selftest"){SeedController.RecoverySelfTest();return;}\nif(args.Length==1&&args[0]=="--cp220f4r-selftest")')
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);apply(p.parse_args().source)
