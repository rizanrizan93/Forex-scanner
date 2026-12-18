#!/usr/bin/env python3
"""Test full-scale younger fallback after the existing slow evidence horizon."""
import argparse
from pathlib import Path

from apply_a7c import change


def apply(root):
    path = root / "native_replay" / "Cp220GrowthSelector.cs"
    source = change(path.read_text(), " DateTime walletBirth,episodeStart,lastFlatAt;",
                    ''' DateTime walletBirth,episodeStart,lastFlatAt,lastComparableEvidenceDay;
 bool GateYoungerCohorts=>autonomousPrimary!=null&&global::NativeArmContext.GetSetting("RESEARCH_F3M_COHORT_DROUGHT_GATE")=="1";
 static bool CohortEligible(DateTime cohort,DateTime wallet,DateTime lastComparable,DateTime at)=>
  cohort<=wallet||at.Date>=lastComparable.Date.AddDays(84);
''')
    source = change(source,
                    "if(episodeGuardEnabled&&Enabled&&walletBirth==default)walletBirth=at;",
                    "if(episodeGuardEnabled&&Enabled&&walletBirth==default){walletBirth=at;lastComparableEvidenceDay=at.Date;}")
    source = change(source, "if(pair.Mode!=Mode){a=pair.Evidence;best=pair.Mode;fallback=true;fallbackUsable++;}",
                    "if(pair.Mode!=Mode){a=pair.Evidence;best=pair.Mode;fallback=true;fallbackUsable++;lastComparableEvidenceDay=at.Date;}")
    source = change(source, "    var pair=CohortBest(cohorts,at.Date,wallet,Mode,btcReady);",
                    '''    var eligible=GateYoungerCohorts
      ?cohorts.Where(book=>CohortEligible(cohortBirth[book.Key],walletBirth,lastComparableEvidenceDay,at))
              .ToDictionary(book=>book.Key,book=>book.Value)
      :cohorts;
    var pair=CohortBest(eligible,at.Date,wallet,Mode,btcReady);
    if(GateYoungerCohorts&&pair.Cohort!=null&&cohortBirth[pair.Cohort]<=walletBirth)lastComparableEvidenceDay=at.Date;''')
    source = change(source, "  }else best=Best(Mode,a);",
                    "  }else{lastComparableEvidenceDay=at.Date;best=Best(Mode,a);}")
    source = change(source, '(GuardAllCohortBirths?" | all-birth episode guard":"")};',
                    '(GuardAllCohortBirths?" | all-birth episode guard":"")'
                    '+(GateYoungerCohorts?" | younger cohort gated by 84-day evidence drought":"")};')
    source = change(source, " public static void AllBirthsGuardSelfTest(){", ''' public static void CohortDroughtSelfTest(){
  var birth=new DateTime(2024,1,1,0,0,0,DateTimeKind.Utc);
  var last=birth.AddDays(28);var younger=birth.AddDays(84);
  if(!CohortEligible(birth,birth,last,last)
     ||CohortEligible(younger,birth,last,last.AddDays(83))
     ||!CohortEligible(younger,birth,last,last.AddDays(84))
     ||CohortEligible(younger,birth,last.AddDays(1),last.AddDays(84)))
   throw new InvalidOperationException("F3M_COHORT_DROUGHT_FIXTURE");
  Console.WriteLine("A8 PASS same-birth evidence, slow-horizon boundary and renewed comparability");
 }
 public static void AllBirthsGuardSelfTest(){''')
    path.write_text(source)
    path = root / "native_replay" / "Replay.cs"
    anchor = 'if(args.Length==1&&args[0]=="--f3m-a8-episode-selftest")'
    path.write_text(change(path.read_text(), anchor,
        'if(args.Length==1&&args[0]=="--f3m-a8-drought-selftest"){Cp220GrowthSelector.CohortDroughtSelfTest();return;}\n'+anchor))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
