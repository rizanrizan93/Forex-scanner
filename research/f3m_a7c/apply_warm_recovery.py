#!/usr/bin/env python3
"""Permit anniversary evidence for wallets that used a prior warm-start cohort."""
import argparse
from pathlib import Path

from apply_a7c import change


AUDIT = "warm-start recovery with anniversary scale"


def apply(root):
    selector = root / "native_replay" / "Cp220GrowthSelector.cs"
    source = change(selector.read_text(), " DateTime walletBirth,episodeStart,lastFlatAt,lastComparableEvidenceDay;",
                    ''' DateTime walletBirth,episodeStart,lastFlatAt,lastComparableEvidenceDay;
 bool recoveredWarmStart;
 bool WarmStartRecovery=>autonomousPrimary!=null&&global::NativeArmContext.GetSetting("RESEARCH_F3M_WARM_START_RECOVERY")=="1";

 static bool RecoveryCohortEligible(DateTime cohort,DateTime primary,DateTime at,bool switched,bool recovered){
  if(cohort==primary)return true;
  if(cohort<primary)return !switched&&at.Date<primary.AddDays(14);
  return recovered&&cohort<at.Date;
 }
''')
    source = change(source, "    var pair=CohortBest(eligible,at.Date,wallet,Mode,btcReady);",
                    '''    if(WarmStartRecovery){
     var primary=autonomousPrimary!.Birth;
     eligible=eligible.Where(book=>RecoveryCohortEligible(cohortBirth[book.Key],primary,at,
                              lastSwitch!=default,recoveredWarmStart))
                      .ToDictionary(book=>book.Key,book=>book.Value);
    }
    var pair=CohortBest(eligible,at.Date,wallet,Mode,btcReady);''')
    source = change(source, "  confirmations++;if(fallback)fallbackSwitches++;",
                    '''  if(WarmStartRecovery&&selectedCohort!=null&&cohortBirth[selectedCohort]<autonomousPrimary!.Birth)
   recoveredWarmStart=true;
  confirmations++;if(fallback)fallbackSwitches++;''')
    source = change(source, '(GateYoungerCohorts?" | younger cohort gated by 84-day evidence drought":"")};',
                    '(GateYoungerCohorts?" | younger cohort gated by 84-day evidence drought":"")'
                    f'+(WarmStartRecovery?" | {AUDIT}":"")}};')
    source = change(source, " public static void CohortDroughtSelfTest(){", ''' public static void WarmRecoverySelfTest(){
  var birth=new DateTime(2024,1,1,0,0,0,DateTimeKind.Utc);
  var older=birth.AddYears(-2);var younger=birth.AddYears(1);
  if(!RecoveryCohortEligible(birth,birth,birth,false,false))
   throw new InvalidOperationException("F3M_WARM_RECOVERY_PRIMARY");
  if(!RecoveryCohortEligible(older,birth,birth.AddDays(13),false,false)
     ||RecoveryCohortEligible(older,birth,birth.AddDays(14),false,false)
     ||RecoveryCohortEligible(older,birth,birth.AddDays(3),true,true)
     ||RecoveryCohortEligible(younger,birth,younger.AddDays(30),true,false)
     ||RecoveryCohortEligible(younger,birth,younger,true,true)
     ||!RecoveryCohortEligible(younger,birth,younger.AddDays(30),true,true))
   throw new InvalidOperationException("F3M_WARM_RECOVERY_CAUSAL_FIXTURE");
  Console.WriteLine("A8 PASS primary, cold-start expiry, confirmed bridge and future cohort exclusion");
 }
 public static void CohortDroughtSelfTest(){''')
    selector.write_text(source)
    replay = root / "native_replay" / "Replay.cs"
    anchor = 'if(args.Length==1&&args[0]=="--f3m-a8-drought-selftest")'
    replay.write_text(change(replay.read_text(), anchor,
        'if(args.Length==1&&args[0]=="--f3m-a8-warm-recovery-selftest"){Cp220GrowthSelector.WarmRecoverySelfTest();return;}\n'+anchor))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
