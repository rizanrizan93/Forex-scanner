#!/usr/bin/env python3
"""Measure realized incumbent performance before accepting a younger shadow cohort."""
from pathlib import Path
import sys

path = Path(sys.argv[1]) / "native_replay/Cp220GrowthSelector.cs"
source = path.read_text()


def edit(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f"Expected exactly one source anchor, found {source.count(old)}: {old}")
    source = source.replace(old, new)


edit(" string? cohortHash;", """ string? cohortHash;
 readonly bool episodeGuardEnabled=Environment.GetEnvironmentVariable("RESEARCH_CP220_F3_EPISODE_GUARD")=="1";
 readonly Dictionary<string,DateTime> cohortBirth=new();
 readonly List<object> episodeGuardRejections=new();
 DateTime walletBirth,episodeStart,lastFlatAt;
 double episodeStartBalance,lastFlatBalance;

 static bool ProtectIncumbent(DateTime birth,DateTime shadowBirth,DateTime start,double opening,
                              DateTime priorAt,double priorBalance,DateTime decision){
  return shadowBirth>birth&&priorAt.Date>start.Date&&priorAt.Date<decision.Date
         &&double.IsFinite(opening)&&opening>0&&double.IsFinite(priorBalance)&&priorBalance>opening;
 }""")
edit("    cohorts.Add(g.Key,modes);", """    cohorts.Add(g.Key,modes);
    if(episodeGuardEnabled)cohortBirth.Add(g.Key,g.First().Birth);""")
edit("  if(!Enabled||!idle||at.Date==lastDay)return;", """  if(episodeGuardEnabled&&Enabled&&walletBirth==default)walletBirth=at;
  if(!Enabled||!idle||at.Date==lastDay)return;
  var priorFlatAt=lastFlatAt;
  var priorFlatBalance=lastFlatBalance;
  if(episodeGuardEnabled&&double.IsFinite(wallet)&&wallet>0){
   if(episodeStart==default){episodeStart=at;episodeStartBalance=wallet;}
   lastFlatAt=at;lastFlatBalance=wallet;
  }""")
edit("  if(lastSwitch!=default&&at<lastSwitch.AddDays(7)){challenger=null;return;}", """  if(lastSwitch!=default&&at<lastSwitch.AddDays(7)){challenger=null;return;}
  if(episodeGuardEnabled&&selectedCohort!=null
     &&ProtectIncumbent(walletBirth,cohortBirth[selectedCohort],episodeStart,episodeStartBalance,
                         priorFlatAt,priorFlatBalance,at)){
   episodeGuardRejections.Add(new{At=at,Incumbent=Mode,Challenger=best,Cohort=selectedCohort,
    WalletBirth=walletBirth,CohortBirth=cohortBirth[selectedCohort],EpisodeStart=episodeStart,
    EpisodeStartBalance=episodeStartBalance,PriorFlatAt=priorFlatAt,PriorFlatBalance=priorFlatBalance});
   challenger=null;
   return;
  }""")
edit("Mode=best;lastSwitch=at;challenger=null;", """Mode=best;lastSwitch=at;challenger=null;
  if(episodeGuardEnabled){episodeStart=at;episodeStartBalance=wallet;}""")
edit("PairwiseEnabled,CohortEnabled,CohortHash=cohortHash,",
     "PairwiseEnabled,CohortEnabled,CohortHash=cohortHash,EpisodeGuardEnabled=episodeGuardEnabled,EpisodeGuardRejections=episodeGuardRejections,")
edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");', """  var decision=t.AddDays(30);
  var opening=t.AddDays(10);
  var settled=t.AddDays(20);
  T(ProtectIncumbent(t,t.AddDays(2),opening,100,settled,113,decision),"episode guard holds profitable incumbent against younger cohort");
  T(!ProtectIncumbent(t,t,opening,100,settled,113,decision),"episode guard retains same-birth fallback");
  T(!ProtectIncumbent(t,t.AddDays(-1),opening,100,settled,113,decision),"episode guard retains older fallback");
  T(!ProtectIncumbent(t,t.AddDays(2),opening,100,settled,99,decision),"episode guard admits fallback after realized loss");
  T(!ProtectIncumbent(t,t.AddDays(2),opening,100,opening,113,decision),"episode guard allows cold start");
  T(!ProtectIncumbent(t,t.AddDays(2),opening,100,decision,113,decision),"episode guard requires strictly prior settled mark");
  T(!ProtectIncumbent(t,t.AddDays(2),opening,100,settled,double.NaN,decision),"episode guard rejects invalid marks");
  Console.WriteLine("CP220F PASS "+c+" fixtures");""")
path.write_text(source)
print("F3 episode guard research overlay applied")
