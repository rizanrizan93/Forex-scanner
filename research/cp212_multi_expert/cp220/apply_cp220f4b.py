#!/usr/bin/env python3
"""CP220F4B: comparable-wallet native shadow cohorts; opt-in, research only.
Apply after F4A. External cohort book must be generated from genuine paired-cost
native portfolio receipts, never scaled historical equity or hindsight seeds.
Selection of cohort is by pre-window capital distance, not realized growth.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/"native_replay/Cp220GrowthSelector.cs"
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
edit(' bool PairwiseEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_PAIRWISE")=="1";', ''' bool PairwiseEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_PAIRWISE")=="1";
 bool CohortEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_COHORT")=="1";
 readonly Dictionary<string,Dictionary<string,Mark[]>> cohorts=new();
 string? cohortHash;
 int cohortAttempts,cohortUsable,cohortSwitches;''')
edit('if(streams.Count!=3)throw new Exception("CP220F_THREE_DONORS");', '''if(streams.Count!=3)throw new Exception("CP220F_THREE_DONORS");
  if(CohortEnabled){
   var cfile=Environment.GetEnvironmentVariable("CP220F4_COHORT_FILE")??throw new Exception("CP220F4_COHORT_REQUIRED");
   cohortHash=Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(cfile))).ToLowerInvariant();
   if(cohortHash!=Environment.GetEnvironmentVariable("CP220F4_COHORT_SHA256"))throw new Exception("CP220F4_COHORT_HASH");
   var lines=File.ReadAllLines(cfile);
   if(lines.Length<2||lines[0]!="cohort,birth_utc,mark_utc,mode,quality,normal,stress")throw new Exception("CP220F4_COHORT_SCHEMA");
   var rows4=lines.Skip(1).Select(l=>{
    var v=l.Split(',');
    if(v.Length!=7||string.IsNullOrWhiteSpace(v[0])||v[3] is not ("I" or "X" or "M")||v[4]!="FRESH")throw new Exception("CP220F4_COHORT_ROW");
    var birth=DateTimeOffset.Parse(v[1],CultureInfo.InvariantCulture);
    var t=DateTimeOffset.Parse(v[2],CultureInfo.InvariantCulture);
    double n=double.Parse(v[5],CultureInfo.InvariantCulture),st=double.Parse(v[6],CultureInfo.InvariantCulture);
    if(birth.Offset!=TimeSpan.Zero||t.Offset!=TimeSpan.Zero||t<=birth||!double.IsFinite(n)||!double.IsFinite(st)||n<=0||st<=0)throw new Exception("CP220F4_COHORT_MARK");
    return (Id:v[0],Birth:birth.UtcDateTime,Mode:v[3],Mark:new Mark(t.UtcDateTime,n,st));
   }).GroupBy(x=>x.Id);
   foreach(var g in rows4){
    if(g.Select(x=>x.Birth).Distinct().Count()!=1)throw new Exception("CP220F4_COHORT_BIRTH");
    var modes=new Dictionary<string,Mark[]>();
    foreach(var m in g.GroupBy(x=>x.Mode)){
     var marks=m.Select(x=>x.Mark).OrderBy(x=>x.At).ToArray();
     if(marks.Select(x=>x.At).Distinct().Count()!=marks.Length)throw new Exception("CP220F4_COHORT_DUP_MARK");
     modes.Add(m.Key,marks);
    }
    if(modes.Count!=3)throw new Exception("CP220F4_COHORT_THREE_DONORS");
    cohorts.Add(g.Key,modes);
   }
  }''')
edit(" public void Advance(DateTime at,double wallet,bool idle,bool btcReady){", ''' // Nearest scale per challenger is fixed BEFORE checking its return or DD.
 // On each candidate pair use common prior dates; a cohort is not a live wallet.
 static (string Mode,Score[] Evidence,string? Cohort) CohortBest(Dictionary<string,Dictionary<string,Mark[]>> books,DateTime at,double wallet,string current,bool btcReady){
  if(!double.IsFinite(wallet)||wallet<=0)return (current,Array.Empty<Score>(),null);
  var choices=new List<(string Mode,Score[] Evidence,string Cohort,double Uplift)>();
  foreach(var donor in new[]{"I","X","M"}.Where(d=>d!=current)){
   if(donor=="M"&&!btcReady)continue;
   var comparable=new List<(string Id,Score[] Evidence,double Distance)>();
   foreach(var book in books){
    var pair=Scores(book.Value,at,wallet,new[]{current,donor});
    if(pair.Length!=2)continue;
    // Always require comparable paired balances, even if MATCH_ALL is disabled.
    if(pair.Any(s=>s.StartN<wallet*.25||s.StartN>wallet*4||s.StartS<wallet*.25||s.StartS>wallet*4))continue;
    double distance=pair.Sum(s=>Math.Abs(Math.Log(s.StartN/wallet))+Math.Abs(Math.Log(s.StartS/wallet)));
    comparable.Add((book.Key,pair,distance));
   }
   if(comparable.Count==0)continue;
   var selected=comparable.OrderBy(x=>x.Distance).ThenBy(x=>x.Id,StringComparer.Ordinal).First();
   if(Best(current,selected.Evidence)!=donor)continue;
   var a=selected.Evidence.Single(x=>x.Mode==current);
   var b=selected.Evidence.Single(x=>x.Mode==donor);
   choices.Add((donor,selected.Evidence,selected.Id,Math.Min(b.N-a.N,b.S-a.S)));
  }
  if(choices.Count==0)return (current,Array.Empty<Score>(),null);
  var best=choices.OrderByDescending(x=>x.Uplift).ThenBy(x=>x.Mode,StringComparer.Ordinal).First();
  return (best.Mode,best.Evidence,best.Cohort);
 }
 public void Advance(DateTime at,double wallet,bool idle,bool btcReady){''')
edit("bool fallback=false;\n  string best;", "bool fallback=false;string? selectedCohort=null;\n  string best;")
edit('if(!PairwiseEnabled){challenger=null;return;}\n   fallbackAttempts++;\n   var pair=Pairwise(streams,at.Date,wallet,Mode,btcReady,rejectionReasons);\n   if(pair.Mode==Mode){challenger=null;return;}\n   a=pair.Evidence;best=pair.Mode;fallback=true;fallbackUsable++;', '''best=Mode;
   if(PairwiseEnabled){
    fallbackAttempts++;
    var pair=Pairwise(streams,at.Date,wallet,Mode,btcReady,rejectionReasons);
    if(pair.Mode!=Mode){a=pair.Evidence;best=pair.Mode;fallback=true;fallbackUsable++;}
   }
   if(best==Mode&&CohortEnabled){
    cohortAttempts++;
    var pair=CohortBest(cohorts,at.Date,wallet,Mode,btcReady);
    if(pair.Mode!=Mode){a=pair.Evidence;best=pair.Mode;selectedCohort=pair.Cohort;cohortUsable++;}
   }
   if(best==Mode){challenger=null;return;}''')
edit("if(fallback)fallbackSwitches++;switches.Add(new{At=at,From=Mode,To=best,Wallet=wallet,Evidence=a,FallbackPairwise=fallback});","if(fallback)fallbackSwitches++;if(selectedCohort!=null)cohortSwitches++;switches.Add(new{At=at,From=Mode,To=best,Wallet=wallet,Evidence=a,FallbackPairwise=fallback,Cohort=selectedCohort});")
edit("PairwiseEnabled,FallbackAttempts=", "PairwiseEnabled,CohortEnabled,CohortHash=cohortHash,CohortAttempts=cohortAttempts,CohortUsable=cohortUsable,CohortSwitches=cohortSwitches,FallbackAttempts=")
edit('Console.WriteLine("CP220F PASS "+c+" fixtures");', '''Mark[] Scale4(double capital,double drift)=>Enumerable.Range(0,100).Select(i=>new Mark(t.AddDays(i-100),capital*Math.Exp(i*drift),capital*Math.Exp(i*drift))).ToArray();
  Dictionary<string,Mark[]> Book4(double capital,double x)=>new(){{"I",Scale4(capital,0)},{"X",Scale4(capital,x)},{"M",Scale4(capital,0)}};
  var books4=new Dictionary<string,Dictionary<string,Mark[]>>{{"near",Book4(10000,0)},{"far",Book4(5000,.006)}};
  T(CohortBest(books4,t,10000,"I",true).Mode=="I","F4B nearest scale not best historical return");
  books4["near"]=Book4(10000,.006);
  var c4=CohortBest(books4,t,10000,"I",true);
  T(c4.Mode=="X"&&c4.Cohort=="near","F4B comparable native cohort recovery");
  T(CohortBest(books4,t,1,"I",true).Mode=="I","F4B no extrapolation");
  books4["near"]["X"]=books4["near"]["X"].Append(new Mark(t.AddDays(1),1e99,1e99)).ToArray();
  T(CohortBest(books4,t,10000,"I",true).Evidence.SequenceEqual(c4.Evidence),"F4B future mark isolation");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
p.write_text(s)
print("CP220F4B native cohort fallback applied; feature defaults OFF")
