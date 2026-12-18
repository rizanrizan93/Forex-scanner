#!/usr/bin/env python3
"""Test Medium's existing profitable-episode check for every cohort birth."""
import argparse
from pathlib import Path

from apply_a7c import change


def apply(root):
    path = root / "native_replay" / "Cp220GrowthSelector.cs"
    source = change(path.read_text(),
                    ' readonly bool episodeGuardEnabled=global::NativeArmContext.GetSetting("RESEARCH_CP220_F3_EPISODE_GUARD")=="1";',
                    ''' readonly bool episodeGuardEnabled=global::NativeArmContext.GetSetting("RESEARCH_CP220_F3_EPISODE_GUARD")=="1";
 bool GuardAllCohortBirths=>autonomousPrimary!=null&&global::NativeArmContext.GetSetting("RESEARCH_F3M_GUARD_ALL_BIRTHS")=="1";''')
    source = change(source, "DateTime priorAt,double priorBalance,DateTime decision){",
                    "DateTime priorAt,double priorBalance,DateTime decision,bool allBirths=false){")
    source = change(source, "return shadowBirth>birth&&priorAt.Date>start.Date",
                    "return (allBirths||shadowBirth>birth)&&priorAt.Date>start.Date")
    source = change(source, "priorFlatAt,priorFlatBalance,at)",
                    "priorFlatAt,priorFlatBalance,at,GuardAllCohortBirths)")
    source = change(source, 'native portfolio shadows not order-level counterfactuals"};',
                    'native portfolio shadows not order-level counterfactuals"+(GuardAllCohortBirths?" | all-birth episode guard":"")};')
    source = change(source, " public static void SelfTest(){", ''' public static void AllBirthsGuardSelfTest(){
  var birth=new DateTime(2024,1,1,0,0,0,DateTimeKind.Utc);
  var prior=birth.AddDays(2);var decision=prior.AddDays(1);
  if(ProtectIncumbent(birth,birth,birth,100,prior,113,decision)
     ||!ProtectIncumbent(birth,birth,birth,100,prior,113,decision,true)
     ||!ProtectIncumbent(birth,birth.AddDays(-1),birth,100,prior,113,decision,true)
     ||ProtectIncumbent(birth,birth,birth,100,prior,99,decision,true)
     ||ProtectIncumbent(birth,birth,birth,100,decision,113,decision,true))
   throw new InvalidOperationException("F3M_GUARD_ALL_BIRTHS_FIXTURE");
  Console.WriteLine("A8 PASS profitable same-birth and older cohorts, realized-loss release and strict prior marks");
 }
 public static void SelfTest(){''')
    path.write_text(source)
    path = root / "native_replay" / "Replay.cs"
    anchor = 'if(args.Length==1&&args[0]=="--cp220f-selftest")'
    path.write_text(change(path.read_text(), anchor,
        'if(args.Length==1&&args[0]=="--f3m-a8-episode-selftest"){Cp220GrowthSelector.AllBirthsGuardSelfTest();return;}\n'+anchor))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
