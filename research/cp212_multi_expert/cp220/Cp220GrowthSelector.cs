using System;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using System.Security.Cryptography;
// Research-only portfolio selector. Observations come from isolated native reference portfolios.
// No order-level independent counterfactual claim. No calendar routing. No MC gate.
sealed class Cp220GrowthSelector {
 record Mark(DateTime At,double N,double S);
 record Score(string Mode,double N,double S,double RecentN,double RecentS,double DD,double StartN,double StartS,DateTime Known,int Observations);
 readonly Dictionary<string,Mark[]> streams=new();
 readonly List<object> switches=new();
 public bool Enabled{get;}
 public string Mode{get;private set;}="I";
 DateTime lastDay,lastSwitch,challengerDay;
 string? challenger;
 int evaluates,missing,confirmations;
 string? hash;
 public Cp220GrowthSelector(){
  Enabled=Environment.GetEnvironmentVariable("RESEARCH_CP220F_GROWTH")=="1";
  if(!Enabled)return;
  var file=Environment.GetEnvironmentVariable("CP201_SHADOW_FILE")??throw new Exception("CP220F_SHADOW_REQUIRED");
  var bytes=File.ReadAllBytes(file);hash=Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
  if(hash!=Environment.GetEnvironmentVariable("CP220F_SHADOW_SHA256"))throw new Exception("CP220F_SHADOW_HASH");
  var rows=File.ReadLines(file).Skip(1).Select(l=>{
   var v=l.Split(',');if(v.Length!=5||v[1] is not ("I" or "X" or "M")||v[2]!="FRESH")throw new Exception("CP220F_SHADOW_SCHEMA");
   var t=DateTimeOffset.Parse(v[0],CultureInfo.InvariantCulture);double n=double.Parse(v[3],CultureInfo.InvariantCulture),s=double.Parse(v[4],CultureInfo.InvariantCulture);
   if(t.Offset!=TimeSpan.Zero||!double.IsFinite(n)||!double.IsFinite(s)||n<=0||s<=0)throw new Exception("CP220F_SHADOW_MARK");
   return (Mode:v[1],Mark:new Mark(t.UtcDateTime,n,s));
  }).GroupBy(r=>r.Mode);
  foreach(var g in rows){var a=g.Select(r=>r.Mark).OrderBy(r=>r.At).ToArray();if(a.Select(r=>r.At).Distinct().Count()!=a.Length)throw new Exception("CP220F_DUP_MARK");streams.Add(g.Key,a);}
  if(streams.Count!=3)throw new Exception("CP220F_THREE_DONORS");
 }
 static Score[] Scores(Dictionary<string,Mark[]> p,DateTime at,double wallet){
  if(!double.IsFinite(wallet)||wallet<=0)return Array.Empty<Score>();
  var donors=new[]{"I","X","M"};
  var maps=donors.Select(d=>p[d].Where(m=>m.At<at&&m.At>=at.AddDays(-100)).ToDictionary(m=>m.At)).ToArray();
  var common=maps[0].Keys.Where(t=>maps[1].ContainsKey(t)&&maps[2].ContainsKey(t)).OrderBy(t=>t).ToArray();
  if(common.Length<11||common[^1]<at.AddDays(-4))return Array.Empty<Score>();
  int e=common.Length-1;
  int Anchor(int days,int min,int tolerance){int b=Array.FindLastIndex(common,t=>t<=common[e].AddDays(-days));return b>=0&&common[b]>=common[e].AddDays(-days-tolerance)&&e-b>=min?b:-1;}
  int fast=Anchor(14,10,4);if(fast<0)return Array.Empty<Score>();
  int mid=Anchor(28,20,7),slow=Anchor(84,60,9);
  var output=new List<Score>();
  for(int d=0;d<3;d++){
   var a=maps[d];var z=a[common[e]];var f=a[common[fast]];
   // Compare at starting capital of the scoring window, not its terminal capital.
   // Native main wallet still uses its own lot and margin constraints.
   if(wallet<1000&&(f.N<wallet*.25||f.N>wallet*4||f.S<wallet*.25||f.S>wallet*4))continue;
   var horizons=new[]{(fast,.50),(mid,.30),(slow,.20)}.Where(x=>x.Item1>=0).ToArray();
   double w=horizons.Sum(x=>x.Item2);
   double ScoreAt(bool stress)=>horizons.Sum(h=>h.Item2*28/Math.Max(1,(common[e]-common[h.Item1]).TotalDays)*Math.Log((stress?z.S:z.N)/(stress?a[common[h.Item1]].S:a[common[h.Item1]].N)))/w;
   int b=horizons.Min(h=>h.Item1);double pn=a[common[b]].N,ps=a[common[b]].S,dd=0;
   for(int j=b+1;j<=e;j++){var m=a[common[j]];pn=Math.Max(pn,m.N);ps=Math.Max(ps,m.S);dd=Math.Max(dd,Math.Max(1-m.N/pn,1-m.S/ps));}
   output.Add(new(donors[d],ScoreAt(false),ScoreAt(true),Math.Log(z.N/f.N),Math.Log(z.S/f.S),dd,f.N,f.S,z.At,e-fast));
  }
  return output.ToArray();
 }
 static string Best(string current,Score[] a){
  var active=a.FirstOrDefault(s=>s.Mode==current);if(active==null)return current;
  return a.Where(s=>s.Mode!=current&&s.RecentN>0&&s.RecentS>0&&s.N>0&&s.S>0&&s.DD<.60&&s.N>active.N+.025&&s.S>active.S+.025).OrderByDescending(s=>Math.Min(s.N,s.S)).ThenBy(s=>s.Mode,StringComparer.Ordinal).Select(s=>s.Mode).FirstOrDefault()??current;
 }
 public void Advance(DateTime at,double wallet,bool idle){
  if(!Enabled||!idle||at.Date==lastDay)return;
  lastDay=at.Date;evaluates++;
  var a=Scores(streams,at.Date,wallet);
  if(a.Length<2||!a.Any(s=>s.Mode==Mode)){missing++;challenger=null;return;}
  string best=Best(Mode,a);
  if(best==Mode){challenger=null;return;}
  if(lastSwitch!=default&&at<lastSwitch.AddDays(7)){challenger=null;return;}
  if(challenger!=best||at.Date>challengerDay.AddDays(4)){challenger=best;challengerDay=at.Date;return;}
  confirmations++;switches.Add(new{At=at,From=Mode,To=best,Wallet=wallet,Evidence=a});Mode=best;lastSwitch=at;challenger=null;
 }
 public object Audit()=>new{Enabled,Mode,Hash=hash,Evaluations=evaluates,Missing=missing,Confirmations=confirmations,Switches=switches,Policy="14/28/84d paired growth 50/30/20; strictly prior common marks; 7d dwell, two evaluations; compare both costs, hard trailing DD60; no MC gate; native portfolio shadows not order-level counterfactuals"};
 public static void SelfTest(){
  var t=new DateTime(2024,6,1,0,0,0,DateTimeKind.Utc);
  Mark[] A(double n,double s)=>Enumerable.Range(0,100).Select(i=>new Mark(t.AddDays(i-100),100*Math.Exp(i*n),100*Math.Exp(i*s))).ToArray();
  var p=new Dictionary<string,Mark[]>{{"I",A(0,0)},{"X",A(.01,.008)},{"M",A(.02,.015)}};
  int c=0;void T(bool x,string n){if(!x)throw new Exception("CP220F_FAIL "+n);c++;Console.WriteLine("PASS "+n);}
  var b=Scores(p,t,1000);T(b.Length==3&&Best("I",b)=="M","paired growth");
  p["M"]=p["M"].Append(new Mark(t,1e99,1e99)).ToArray();T(Scores(p,t,1000).SequenceEqual(b),"same-clock perturbation");
  p["M"]=p["M"].Append(new Mark(t.AddDays(1),1e99,1e99)).ToArray();T(Scores(p,t,1000).SequenceEqual(b),"future perturbation");
  p["M"]=A(.02,-.015);T(Best("I",Scores(p,t,1000))=="X","paired cost conflict");
  p["M"]=A(.02,.015).TakeLast(5).ToArray();T(Scores(p,t,1000).Length==0,"sparse common");
  p["M"]=A(.02,.015);T(Scores(p,t,100).All(s=>s.Mode!="M"),"cold wallet comparability");
  T(Best("M",b.Where(s=>s.Mode!="M").ToArray())=="M","missing incumbent retains");
  T(Best("I",b.Select(s=>s with{DD=.61}).ToArray())=="I","drawdown guard");
  Console.WriteLine("CP220F PASS "+c+" fixtures");
 }
}
