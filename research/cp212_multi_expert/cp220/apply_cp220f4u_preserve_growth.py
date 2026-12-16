#!/usr/bin/env python3
"""F4U: isolated F3-only growth preservation candidate (research).
Apply AFTER original F/F2/F3, not the rejected F4H..T chain.
Default OFF. Uses strictly prior paired native marks already in F3.
No changes to execution geometry, capital, leverage, margin or risk budgets.
"""
import argparse
from pathlib import Path

def apply(root):
    p=root/"native_replay/Cp220GrowthSelector.cs"
    s=p.read_text()
    def edit(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError(f"F3 anchor: {a[:130]}")
        s=s.replace(a,b,1)
    edit(' int evaluates,missing,confirmations;',
         ''' int evaluates,missing,confirmations;
 static bool PreserveGrowth=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4U_PRESERVE_GROWTH")=="1";
 int preservationBlocks;
 readonly List<object> preservationRejected=new();
 // Cumulative growth of independent same-birth native portfolios on
 // identical prior dates. Not actual-wallet counterfactuals or a forecast.
 static (double I_N,double I_S,double C_N,double C_S)? Lifetime(
  Dictionary<string,Mark[]> book,DateTime day,string current,string challenger){
  if(!book.ContainsKey(current)||!book.ContainsKey(challenger)||book.Count!=3)return null;
  var maps=book.ToDictionary(k=>k.Key,k=>k.Value.Where(m=>m.At<day).ToDictionary(m=>m.At));
  var common=maps[current].Keys.Where(t=>maps.Values.All(v=>v.ContainsKey(t))).OrderBy(t=>t).ToArray();
  if(common.Length<11||common[^1]<day.AddDays(-4))return null;
  var a=maps[current];var b=maps[challenger];
  var f=common[0];var z=common[^1];
  return (Math.Log(a[z].N/a[f].N),Math.Log(a[z].S/a[f].S),
          Math.Log(b[z].N/b[f].N),Math.Log(b[z].S/b[f].S));
 }
 static bool Preserve(Score active,(double I_N,double I_S,double C_N,double C_S)? lifetime,bool enabled)=>
  enabled&&active.RecentN>0&&active.RecentS>0&&active.DD<.60&&lifetime.HasValue&&
  double.IsFinite(lifetime.Value.I_N)&&double.IsFinite(lifetime.Value.I_S)&&
  double.IsFinite(lifetime.Value.C_N)&&double.IsFinite(lifetime.Value.C_S)&&
  lifetime.Value.I_N>lifetime.Value.C_N&&lifetime.Value.I_S>lifetime.Value.C_S;''')
    edit('  confirmations++;switches.Add(new{At=at,From=Mode,To=best,Wallet=wallet,Evidence=a});',
         '''  if(PreserveGrowth){
   var lifetime=Lifetime(streams,at.Date,Mode,best);
   var active=a.Single(x=>x.Mode==Mode);
   if(Preserve(active,lifetime,true)){
    preservationBlocks++;
    preservationRejected.Add(new{At=at,From=Mode,To=best,Wallet=wallet,
     IncumbentN=lifetime!.Value.I_N,IncumbentS=lifetime.Value.I_S,
     ChallengerN=lifetime.Value.C_N,ChallengerS=lifetime.Value.C_S,Evidence=a});
    challenger=null;return;
   }
  }
  confirmations++;switches.Add(new{At=at,From=Mode,To=best,Wallet=wallet,Evidence=a});''')
    edit('Confirmations=confirmations,Switches=switches,',
         'Confirmations=confirmations,PreserveGrowth,PreservationBlocks=preservationBlocks,PreservationRejected=preservationRejected,Switches=switches,')
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");',
         '''  var incumbentU=new Score("I",.1,.1,.05,.05,.1,100,100,t.AddDays(-1),14);
  var pairU=(.5,.4,.2,.1);
  T(Preserve(incumbentU,pairU,true),"F4U productive incumbent paired cumulative dominance");
  T(!Preserve(incumbentU,pairU,false),"F4U default disabled");
  T(!Preserve(incumbentU with{RecentS=-.01},pairU,true),"F4U permits exit if recent stress weak");
  T(!Preserve(incumbentU with{DD=.60},pairU,true),"F4U permits exit at critical shadow DD");
  T(!Preserve(incumbentU,(.5,.1,.2,.4),true),"F4U paired conflict permits legacy decision");
  T(!Preserve(incumbentU,null,true),"F4U missing lifetime preserves legacy decision");
  var bookU=new Dictionary<string,Mark[]>{{"I",A(.02,.015)},{"X",A(.01,.008)},{"M",A(0,0)}};
  var lU=Lifetime(bookU,t,"I","X");
  T(lU.HasValue&&lU.Value.I_N>lU.Value.C_N&&lU.Value.I_S>lU.Value.C_S,"F4U lifetime common marks");
  bookU["X"]=bookU["X"].Append(new Mark(t,1e99,1e99)).Append(new Mark(t.AddDays(1),1e99,1e99)).ToArray();
  T(Lifetime(bookU,t,"I","X")==lU,"F4U same-day and future marks ignored");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    p.write_text(s)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);apply(p.parse_args().source)
