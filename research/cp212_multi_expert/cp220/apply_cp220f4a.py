#!/usr/bin/env python3
"""CP220F4A: opt-in paired coverage fallback + reason telemetry.
Apply AFTER F, F2, F3 to pinned CP205C source. Research-only.
No donor geometry, lot, margin, DD guard, dwell or calendar changes.
Does not solve scale mismatch or independent donor state.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/"native_replay/Cp220GrowthSelector.cs"
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
edit(" int evaluates,missing,confirmations;", """ int evaluates,missing,confirmations;
 int fallbackAttempts,fallbackUsable,fallbackSwitches;
 readonly Dictionary<string,int> rejectionReasons=new();
 static void Count(Dictionary<string,int>? r,string key){
  if(r!=null)r[key]=r.TryGetValue(key,out var n)?n+1:1;
 }
 bool PairwiseEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_PAIRWISE")=="1";""")
edit("static Score[] Scores(Dictionary<string,Mark[]> p,DateTime at,double wallet){", "static Score[] Scores(Dictionary<string,Mark[]> p,DateTime at,double wallet,string[]? selected=null,Dictionary<string,int>? reasons=null){")
edit("if(!double.IsFinite(wallet)||wallet<=0)return Array.Empty<Score>();", 'if(!double.IsFinite(wallet)||wallet<=0){Count(reasons,"INVALID_WALLET");return Array.Empty<Score>();}')
edit('var donors=new[]{"I","X","M"};', 'var donors=selected??new[]{"I","X","M"};')
edit("maps[1].ContainsKey(t)&&maps[2].ContainsKey(t)", "maps.Skip(1).All(m=>m.ContainsKey(t))")
edit("if(common.Length<11||common[^1]<at.AddDays(-4))return Array.Empty<Score>();", '''if(common.Length<11){Count(reasons,"INSUFFICIENT_COMMON_MARKS");return Array.Empty<Score>();}
  if(common[^1]<at.AddDays(-4)){Count(reasons,"STALE_COMMON_MARK");return Array.Empty<Score>();}''')
edit("int fast=Anchor(14,10,4);if(fast<0)return Array.Empty<Score>();", 'int fast=Anchor(14,10,4);if(fast<0){Count(reasons,"FAST_ANCHOR_MISSING");return Array.Empty<Score>();}')
edit("for(int d=0;d<3;d++){", "for(int d=0;d<donors.Length;d++){")
edit('if((Environment.GetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL")=="1"||wallet<1000)&&(f.N<wallet*.25||f.N>wallet*4||f.S<wallet*.25||f.S>wallet*4))continue;', '''if((Environment.GetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL")=="1"||wallet<1000)&&(f.N<wallet*.25||f.N>wallet*4||f.S<wallet*.25||f.S>wallet*4)){
    Count(reasons,"WALLET_MISMATCH_"+donors[d]);continue;
   }''')
edit(" public void Advance(DateTime at,double wallet,bool idle,bool btcReady){", ''' // Only compare incumbent and challenger on the SAME pair-specific dates.
 // Never infer incumbent performance, extrapolate a wallet, or authorize a missing donor.
 static (string Mode,Score[] Evidence) Pairwise(Dictionary<string,Mark[]> p,DateTime at,double wallet,string current,bool btcReady,Dictionary<string,int>? reasons=null){
  var choices=new List<(string Mode,Score[] Evidence,double Uplift)>();
  foreach(var donor in new[]{"I","X","M"}.Where(d=>d!=current)){
   if(donor=="M"&&!btcReady){Count(reasons,"PAIR_BTC_UNAVAILABLE");continue;}
   var pair=Scores(p,at,wallet,new[]{current,donor},reasons);
   if(pair.Length!=2){Count(reasons,"PAIR_NOT_COMPARABLE_"+donor);continue;}
   if(Best(current,pair)!=donor)continue;
   var incumbent=pair.Single(x=>x.Mode==current);
   var candidate=pair.Single(x=>x.Mode==donor);
   choices.Add((donor,pair,Math.Min(candidate.N-incumbent.N,candidate.S-incumbent.S)));
  }
  if(choices.Count==0)return (current,Array.Empty<Score>());
  var best=choices.OrderByDescending(x=>x.Uplift).ThenBy(x=>x.Mode,StringComparer.Ordinal).First();
  return (best.Mode,best.Evidence);
 }
 public void Advance(DateTime at,double wallet,bool idle,bool btcReady){''')
edit("var a=Available(Scores(streams,at.Date,wallet),Mode,btcReady);\n  if(a.Length<2||!a.Any(s=>s.Mode==Mode)){missing++;challenger=null;return;}\n  string best=Best(Mode,a);", '''var raw=Scores(streams,at.Date,wallet,null,rejectionReasons);
  var a=Available(raw,Mode,btcReady);
  if(raw.Length!=a.Length)Count(rejectionReasons,"BTC_UNAVAILABLE");
  bool fallback=false;
  string best;
  if(a.Length<2||!a.Any(s=>s.Mode==Mode)){
   missing++; // preserve original missing definition for comparison to F3
   if(!a.Any(s=>s.Mode==Mode))Count(rejectionReasons,"INCUMBENT_UNAVAILABLE");
   if(a.Length<2)Count(rejectionReasons,"FEWER_THAN_TWO_ELIGIBLE");
   if(!PairwiseEnabled){challenger=null;return;}
   fallbackAttempts++;
   var pair=Pairwise(streams,at.Date,wallet,Mode,btcReady,rejectionReasons);
   if(pair.Mode==Mode){challenger=null;return;}
   a=pair.Evidence;best=pair.Mode;fallback=true;fallbackUsable++;
  }else best=Best(Mode,a);''')
edit("confirmations++;switches.Add(new{At=at,From=Mode,To=best,Wallet=wallet,Evidence=a});", "confirmations++;if(fallback)fallbackSwitches++;switches.Add(new{At=at,From=Mode,To=best,Wallet=wallet,Evidence=a,FallbackPairwise=fallback});")
edit("Confirmations=confirmations,Switches=switches,", "Confirmations=confirmations,PairwiseEnabled,FallbackAttempts=fallbackAttempts,FallbackUsable=fallbackUsable,FallbackSwitches=fallbackSwitches,RejectionReasons=rejectionReasons,Switches=switches,")
edit('Console.WriteLine("CP220F PASS "+c+" fixtures");', '''var q4=new Dictionary<string,Mark[]>{{"I",A(0,0)},{"X",A(.006,.005)},{"M",A(.02,.015).TakeLast(5).ToArray()}};
  T(Scores(q4,t,150).Length==0,"F4 baseline third donor starvation");
  var pair4=Pairwise(q4,t,150,"I",true);
  T(pair4.Mode=="X"&&pair4.Evidence.Length==2&&pair4.Evidence.All(x=>x.Known<t),"F4 pairwise same-date recovery");
  q4["X"]=q4["X"].Append(new Mark(t,1e99,1e99)).Append(new Mark(t.AddDays(1),1e99,1e99)).ToArray();
  T(Pairwise(q4,t,150,"I",true).Evidence.SequenceEqual(pair4.Evidence),"F4 same-day and future perturbation");
  T(Pairwise(q4,t,1,"I",true).Mode=="I","F4 cannot bypass wallet gate");
  q4["M"]=A(.006,.005);q4["X"]=A(.02,.015).TakeLast(5).ToArray();
  T(Pairwise(q4,t,150,"I",false).Mode=="I","F4 BTC readiness");
  T(Pairwise(q4,t,150,"I",true).Mode=="M","F4 BTC available");
  q4["I"]=A(0,0).TakeLast(5).ToArray();
  T(Pairwise(q4,t,150,"I",true).Mode=="I","F4 incumbent missing remains no-switch");
  q4["I"]=A(0,0);q4["M"]=A(.006,-.005);
  T(Pairwise(q4,t,150,"I",true).Mode=="I","F4 paired cost disagreement");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
p.write_text(s)
print("CP220F4A pairwise fallback and explicit reason telemetry applied; feature defaults OFF")
