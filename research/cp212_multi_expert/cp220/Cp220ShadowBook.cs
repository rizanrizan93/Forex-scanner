using System;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using System.Text.Json;
using System.Security.Cryptography;
// REPLAY ONLY: causal diagnostic from separate standalone native portfolios.
// These are path-dependent paired observations, NOT exhaustive independent per-intent outcomes.
// Never mark these rows Independent in the production EvidenceBook.
static class Cp220ShadowBook {
 sealed record Row(string expert,string contract,string symbol,string side,DateTime signal,DateTime known,double wallet_n,double wallet_s,double normal,double stress,bool independent,bool standalone_portfolio);
 public sealed record Vote(string State,int Count,double Lower,double Upper);
 static Row[] rows=Array.Empty<Row>();
 static readonly HashSet<(DateTime,string,string,string)> seen=new();
 static readonly Dictionary<string,long> counts=new();
 static readonly Dictionary<string,long> vetoContracts=new();
 static string? sha;
 static long qualifiedTie,negativeVeto;
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220E_SHADOW")=="1";
 public static string SeedKey(int module,int sl,int tp,int hold,int riskIndex,double risk)=>FormattableString.Invariant($"module-{module}:sl{sl}:tp{tp}:hold{hold}:risk{riskIndex}:actual{risk.ToString("G12",CultureInfo.InvariantCulture)}");
 static bool Pos(double x)=>double.IsFinite(x)&&x>0;
 static Row[] Validate(Row[] a){
  if(a.Any(r=>r.independent||!r.standalone_portfolio||r.signal.Kind!=DateTimeKind.Utc||r.known.Kind!=DateTimeKind.Utc||r.known<=r.signal||!Pos(r.wallet_n)||!Pos(r.wallet_s)||!double.IsFinite(r.normal)||!double.IsFinite(r.stress)||r.normal<=-1||r.stress<=-1||string.IsNullOrWhiteSpace(r.contract)||r.side!="Buy"&&r.side!="Sell"||(r.expert!="CP136A_SEED_NATIVE_B_F040"&&r.expert!="CP200_G_XAU_NATIVE_B_F040")))throw new Exception("CP220E_INVALID_SHADOW_ROW");
  if(a.GroupBy(r=>(r.expert,r.contract,r.symbol,r.side,r.signal)).Any(g=>g.Count()!=1))throw new Exception("CP220E_DUPLICATE_SHADOW_ROW");
  return a;
 }
 public static void Reset(){
  rows=Array.Empty<Row>();seen.Clear();counts.Clear();vetoContracts.Clear();sha=null;qualifiedTie=negativeVeto=0;
  if(!Enabled)return;
  if(!Cp220NativeIntents.Mixed||!Cp220Execution.Enabled)throw new Exception("CP220E_REQUIRES_MIXED_LIFECYCLE");
  var bytes=System.IO.File.ReadAllBytes(Environment.GetEnvironmentVariable("CP220E_SHADOW_BOOK")??throw new Exception("CP220E_BOOK_REQUIRED"));
  sha=Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
  if(sha!=Environment.GetEnvironmentVariable("CP220E_SHADOW_SHA256"))throw new Exception("CP220E_BOOK_HASH");
  // Parse offset timestamps as UTC explicitly; reject non-UTC clock data.
  using var doc=JsonDocument.Parse(bytes);
  rows=Validate(doc.RootElement.EnumerateArray().Select(r=>new Row(r.GetProperty("expert").GetString()!,r.GetProperty("contract").GetString()!,r.GetProperty("symbol").GetString()!,r.GetProperty("side").GetString()!,Parse(r.GetProperty("signal").GetString()!),Parse(r.GetProperty("known").GetString()!),r.GetProperty("wallet_n").GetDouble(),r.GetProperty("wallet_s").GetDouble(),r.GetProperty("normal").GetDouble(),r.GetProperty("stress").GetDouble(),r.GetProperty("independent").GetBoolean(),r.GetProperty("standalone_portfolio").GetBoolean())).ToArray());
 }
 static DateTime Parse(string s){var d=DateTimeOffset.Parse(s,CultureInfo.InvariantCulture);if(d.Offset!=TimeSpan.Zero)throw new Exception("CP220E_NONUTC");return d.UtcDateTime;}
 static Vote Evaluate(IEnumerable<Row> source,string expert,string contract,string symbol,int side,DateTime at,double wallet){
  if(!Pos(wallet)||side!=1&&side!=-1)return new("UNKNOWN",0,0,0);
  var a=source.Where(r=>r.expert==expert&&r.contract==contract&&r.symbol==symbol&&r.side==(side>0?"Buy":"Sell")&&r.known<at&&r.known>=at.AddDays(-730)&&r.wallet_n>=wallet*.5&&r.wallet_n<=wallet*2&&r.wallet_s>=wallet*.5&&r.wallet_s<=wallet*2).OrderBy(r=>r.known).ThenBy(r=>r.signal).TakeLast(32).ToArray();
  if(a.Length<8)return new("UNKNOWN",a.Length,0,0);
  (double Lo,double Hi) B(Func<Row,double> f){var v=a.Select(r=>Math.Log(1+f(r))).ToArray();double m=v.Average(),se=Math.Sqrt(v.Sum(x=>(x-m)*(x-m))/(v.Length-1)/v.Length);return(m-se,m+se);}
  var n=B(r=>r.normal);var s=B(r=>r.stress);double lo=Math.Min(n.Lo,s.Lo),hi=Math.Max(n.Hi,s.Hi);
  return new(lo>0?"QUALIFIED":hi<0?"NEGATIVE":"UNCERTAIN",a.Length,lo,hi);
 }
 public static Vote Seed(string contract,string symbol,int side,DateTime at,double wallet)=>Evaluate(rows,"CP136A_SEED_NATIVE_B_F040",contract,symbol,side,at,wallet);
 public static bool AllowSeed(string contract,string symbol,int side,DateTime at,double wallet){
  if(!Enabled)return true;
  var v=Seed(contract,symbol,side,at,wallet);
  if(seen.Add((at,contract,symbol,side.ToString()))){
   counts[v.State]=counts.GetValueOrDefault(v.State)+1;
   if(v.State=="NEGATIVE"){negativeVeto++;string k=contract+"/"+symbol+"/"+side;vetoContracts[k]=vetoContracts.GetValueOrDefault(k)+1;}
  }
  return v.State!="NEGATIVE";
 }
 public static bool PreferXau(string seedContract,string seedSymbol,int seedSide,string family,int xauSide,DateTime at,double wallet){
  if(!Enabled)return false;
  var g=Evaluate(rows,"CP200_G_XAU_NATIVE_B_F040",family,"XAUUSD",xauSide,at,wallet);
  var s=Seed(seedContract,seedSymbol,seedSide,at,wallet);
  bool yes=g.State=="QUALIFIED"&&(s.State!="QUALIFIED"||g.Lower>s.Lower);
  if(yes)qualifiedTie++;
  return yes;
 }
 public static object Report()=>new{Enabled,Rows=rows.Length,BookSha256=sha,SeedDecisions=counts,NegativeVeto=negativeVeto,VetoContracts=vetoContracts,QualifiedXauTie=qualifiedTie,Scope="RESEARCH: separate native standalone paths only, no production authorization; strict matured paired evidence; unknown retained"};
 public static void SelfTest(){
  var t=new DateTime(2024,6,1,0,0,0,DateTimeKind.Utc);
  var a=Enumerable.Range(1,12).Select(n=>new Row("CP136A_SEED_NATIVE_B_F040","contract","EURUSD","Buy",t.AddDays(-n-1),t.AddDays(-n),100,100,-.02,-.03,false,true)).ToArray();
  int count=0;void Eq(bool ok,string name){if(!ok)throw new Exception("CP220E_FAIL_"+name);count++;Console.WriteLine("PASS "+name);}
  Vote V(IEnumerable<Row> r,string contract="contract",int side=1,double w=100)=>Evaluate(r,"CP136A_SEED_NATIVE_B_F040",contract,"EURUSD",side,t,w);
  Eq(V(a).State=="NEGATIVE","both negative");
  Eq(V(a.Select(r=>r with{stress=.02})).State=="UNCERTAIN","cost conflict");
  Eq(V(a.Select(r=>r with{normal=.02,stress=.03})).State=="QUALIFIED","both positive");
  Eq(V(a.Take(7)).State=="UNKNOWN","sparse");
  Eq(V(a,"other").State=="UNKNOWN","exact contract");
  Eq(V(a,side:-1).State=="UNKNOWN","exact side");
  Eq(V(a,w:300).State=="UNKNOWN","wallet scope");
  Eq(V(a.Select(r=>r with{known=t})).State=="UNKNOWN","same clock");
  Eq(V(a.Select(r=>r with{known=t.AddDays(1)})).State=="UNKNOWN","future");
  Eq(V(a.Append(a[0] with{signal=t,known=t.AddDays(1),normal=100,stress=100}))==V(a),"future perturbation");
  Eq(V(a.Select(r=>r with{signal=r.signal.AddDays(-800),known=r.known.AddDays(-800)})).State=="UNKNOWN","expired evidence");
  bool threw=false;try{Validate(a.Append(a[0]).ToArray());}catch{threw=true;}Eq(threw,"duplicate");
  threw=false;try{Validate(a.Select(r=>r with{independent=true}).ToArray());}catch{threw=true;}Eq(threw,"misrepresented provenance");
  Eq(SeedKey(1020,1,5,4,0,.02)=="module-1020:sl1:tp5:hold4:risk0:actual0.02","native geometry key");
  Console.WriteLine("CP220E PASS "+count+" fixtures");
 }
}
