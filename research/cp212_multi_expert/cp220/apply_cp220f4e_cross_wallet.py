#!/usr/bin/env python3
"""Opt-in paired evidence across independent native cohorts at matching wallet scale."""
import argparse
from pathlib import Path


def apply(root):
    path = root / "native_replay/Cp220GrowthSelector.cs"
    source = path.read_text()

    def edit(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"expected exactly one F4C anchor: {old[:100]}")
        source = source.replace(old, new, 1)

    edit(" int cohortAttempts,cohortUsable,cohortSwitches;", """ int cohortAttempts,cohortUsable,cohortSwitches;
 int crossWalletAttempts,crossWalletUsable,crossWalletSwitches;
 bool CrossWalletEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_CROSS_WALLET")=="1";""")
    edit("  if(CohortEnabled){", """  if(CrossWalletEnabled&&!CohortEnabled)throw new Exception("CP220F4_CROSS_WALLET_REQUIRES_COHORT");
  if(CohortEnabled){""")
    edit(" public void Advance(DateTime at,double wallet,bool idle,bool btcReady){", ''' // Eligible alternatives with absent base evidence may use a different native
 // cohort for each donor. The selected pair shares all scoring dates.
 // Minimize capital distance before inspecting relative performance.
 static (string Mode,Score[] Evidence,string? Pair) CrossWalletBest(
  Dictionary<string,Dictionary<string,Mark[]>> books,DateTime at,double wallet,string incumbent,
  bool btcReady,IReadOnlySet<string> baseModes){
  if(!double.IsFinite(wallet)||wallet<=0)return (incumbent,Array.Empty<Score>(),null);
  var ranked=new List<(string Mode,Score[] Evidence,string Pair,double Increment)>();
  foreach(string challenger in new[]{"I","X","M"}){
   if(challenger==incumbent||challenger=="M"&&!btcReady)continue;
   if(baseModes.Contains(incumbent)&&baseModes.Contains(challenger))continue;
   Score[]? nearest=null;
   string? nearestPair=null;
   double nearestDistance=double.PositiveInfinity;
   foreach(var incumbentBook in books){
    foreach(var challengerBook in books){
     var pair=new Dictionary<string,Mark[]>{
      [incumbent]=incumbentBook.Value[incumbent],[challenger]=challengerBook.Value[challenger]
     };
     var scores=Scores(pair,at,wallet,new[]{incumbent,challenger});
     if(scores.Length!=2||scores.Any(s=>s.StartN<wallet*.25||s.StartN>wallet*4||
                                       s.StartS<wallet*.25||s.StartS>wallet*4))continue;
     double distance=scores.Sum(s=>Math.Abs(Math.Log(s.StartN/wallet))+Math.Abs(Math.Log(s.StartS/wallet)));
     string pairId=incumbent+":"+incumbentBook.Key+"|"+challenger+":"+challengerBook.Key;
     if(distance>nearestDistance||distance==nearestDistance&&StringComparer.Ordinal.Compare(pairId,nearestPair)>=0)continue;
     nearest=scores;nearestDistance=distance;nearestPair=pairId;
    }
   }
   if(nearest==null||Best(incumbent,nearest)!=challenger)continue;
   var prior=nearest.Single(s=>s.Mode==incumbent);
   var next=nearest.Single(s=>s.Mode==challenger);
   ranked.Add((challenger,nearest,nearestPair!,Math.Min(next.N-prior.N,next.S-prior.S)));
  }
  if(ranked.Count==0)return (incumbent,Array.Empty<Score>(),null);
  var best=ranked.OrderByDescending(s=>s.Increment).ThenBy(s=>s.Mode,StringComparer.Ordinal).First();
  return (best.Mode,best.Evidence,best.Pair);
 }
 public void Advance(DateTime at,double wallet,bool idle,bool btcReady){''')
    edit("bool fallback=false;string? selectedCohort=null;",
         "bool fallback=false;string? selectedCohort=null;string? crossWalletPair=null;")
    edit("""   if(best==Mode){challenger=null;return;}
  }else best=Best(Mode,a);
  if(best==Mode){challenger=null;return;}""", """  }else best=Best(Mode,a);
  if(best==Mode&&CrossWalletEnabled&&a.Length<3){
   crossWalletAttempts++;
   var pair=CrossWalletBest(cohorts,at.Date,wallet,Mode,btcReady,a.Select(s=>s.Mode).ToHashSet(StringComparer.Ordinal));
   if(pair.Mode!=Mode){a=pair.Evidence;best=pair.Mode;crossWalletPair=pair.Pair;crossWalletUsable++;}
  }
  if(best==Mode){challenger=null;return;}""")
    edit("if(selectedCohort!=null)cohortSwitches++;", "if(selectedCohort!=null)cohortSwitches++;if(crossWalletPair!=null)crossWalletSwitches++;")
    edit("FallbackPairwise=fallback,Cohort=selectedCohort", "FallbackPairwise=fallback,Cohort=selectedCohort,CrossWalletPair=crossWalletPair")
    edit("CohortSwitches=cohortSwitches,FallbackAttempts=", """CohortSwitches=cohortSwitches,CrossWalletEnabled,
 CrossWalletAttempts=crossWalletAttempts,CrossWalletUsable=crossWalletUsable,
 CrossWalletSwitches=crossWalletSwitches,FallbackAttempts=""")
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");', '''  var two4=new Dictionary<string,Dictionary<string,Mark[]>>{
   ["inc"]=new(){{"I",Scale4(100,0)},{"X",Scale4(10000,.006)},{"M",Scale4(10000,0)}},
   ["chal"]=new(){{"I",Scale4(10000,0)},{"X",Scale4(100,.006)},{"M",Scale4(10000,0)}}
  };
  var none4=new HashSet<string>();
  T(CohortBest(two4,t,100,"I",true).Mode=="I","cross-wallet fixture: common cohort ineligible");
  var cross4=CrossWalletBest(two4,t,100,"I",true,none4);
  T(cross4.Mode=="X"&&cross4.Pair=="I:inc|X:chal","cross-wallet recovers comparable native streams");
  T(CrossWalletBest(two4,t,100,"I",true,new HashSet<string>{"I","X"}).Mode=="I","base comparable pair remains authoritative");
  T(CrossWalletBest(two4,t,1,"I",true,none4).Mode=="I","cross-wallet no scale extrapolation");
  two4["chal"]["X"]=two4["chal"]["X"].Append(new Mark(t,1e99,1e99)).ToArray();
  T(CrossWalletBest(two4,t,100,"I",true,none4).Evidence.SequenceEqual(cross4.Evidence),"cross-wallet strict decision prefix");
  two4["chal"]["M"]=two4["chal"]["X"];two4["chal"]["X"]=Scale4(10000,.006);
  T(CrossWalletBest(two4,t,100,"I",false,none4).Mode=="I","cross-wallet requires prior BTC for M");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    path.write_text(source)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
