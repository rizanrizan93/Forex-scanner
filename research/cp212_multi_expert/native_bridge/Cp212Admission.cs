using System.Globalization;
using System.Security.Cryptography;

// Offline replay only. Candidates reuse the exact existing native entry/exit path.
// Not the original CP187 reference, not a live cBot or a full donor transplant.
sealed class Cp212Admission {
 internal sealed record Pair(string Symbol,int Side,string Origin,DateTime Entry,DateTime Known,double Normal,double Stress,double WalletN,double WalletS);
 internal sealed record Candidate(string Symbol,int Side,string Origin);
 readonly Pair[] rows;
 readonly Dictionary<(string,int,string),Pair[]> scoped;
 readonly bool enabled;
 long checks,permits;
 public Cp212Admission() {
  enabled=Environment.GetEnvironmentVariable("RESEARCH_CP212_ADMISSION")=="1";
  if(!enabled){rows=Array.Empty<Pair>();scoped=new();return;}
  if(AdaptiveGrowthBrain.Enabled||AdaptiveGrowthBrain.HybridEnabled||AdaptiveGrowthBrain.DonorEnabled||AdaptiveGrowthBrain.ReferenceEnabled||Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")=="1"||Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW") is not {Length:>0})throw new Exception("CP212_REQUIRES_ORIGINAL_CAAE_FALLBACK");
  var profile=Environment.GetEnvironmentVariable("RESEARCH_CONFIGS")??throw new Exception("CP212_MISSING_PROFILE");
  var profileHash=Environment.GetEnvironmentVariable("CP212_PROFILE_SHA256")??throw new Exception("CP212_MISSING_PROFILE_HASH");
  if(!Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(profile))).Equals(profileHash,StringComparison.OrdinalIgnoreCase))throw new Exception("CP212_PROFILE_HASH");
  var path=Environment.GetEnvironmentVariable("CP212_PAIRED_FILE")??throw new Exception("CP212_MISSING_REFERENCE");
  var expected=Environment.GetEnvironmentVariable("CP212_PAIRED_SHA256")??throw new Exception("CP212_MISSING_REFERENCE_HASH");
  byte[] bytes=File.ReadAllBytes(path);
  if(!Convert.ToHexString(SHA256.HashData(bytes)).Equals(expected,StringComparison.OrdinalIgnoreCase))throw new Exception("CP212_REFERENCE_HASH");
  using var reader=new StringReader(System.Text.Encoding.UTF8.GetString(bytes));
  if(reader.ReadLine()!="symbol,side,origin,entry,known,normal,stress,wallet_normal,wallet_stress")throw new Exception("CP212_REFERENCE_HEADER");
  var a=new List<Pair>();string? line;
  DateTime T(string x)=>DateTimeOffset.Parse(x,CultureInfo.InvariantCulture).UtcDateTime;
  double D(string x)=>double.Parse(x,CultureInfo.InvariantCulture);
  while((line=reader.ReadLine())!=null){
   var v=line.Split(',');if(v.Length!=9)throw new Exception("CP212_REFERENCE_COLUMNS");
   var z=new Pair(v[0],int.Parse(v[1],CultureInfo.InvariantCulture),v[2],T(v[3]),T(v[4]),D(v[5]),D(v[6]),D(v[7]),D(v[8]));Validate(z);a.Add(z);
  }
  rows=a.ToArray();scoped=Index(rows);
 }
 internal static void Validate(Pair x){
  if(x.Symbol is not ("XAUUSD" or "EURUSD" or "BTCUSD")||x.Side is not (1 or -1)||string.IsNullOrWhiteSpace(x.Origin)||x.Entry.Kind!=DateTimeKind.Utc||x.Known.Kind!=DateTimeKind.Utc||x.Known<x.Entry||!double.IsFinite(x.Normal)||!double.IsFinite(x.Stress)||x.Normal<=-1||x.Stress<=-1||!double.IsFinite(x.WalletN)||!double.IsFinite(x.WalletS)||x.WalletN<=0||x.WalletS<=0)throw new Exception("CP212_BAD_PAIR");
 }
 static Dictionary<(string,int,string),Pair[]> Index(Pair[] a)=>a.GroupBy(x=>(x.Symbol,x.Side,x.Origin)).ToDictionary(x=>x.Key,x=>x.OrderBy(z=>z.Known).ThenBy(z=>z.Entry).ToArray());
 internal static double? Score(IEnumerable<Pair> history,DateTime at,Candidate c,double wallet){
  if(!double.IsFinite(wallet)||wallet<=0)return null;
  var a=history.Where(x=>x.Symbol==c.Symbol&&x.Side==c.Side&&x.Origin==c.Origin&&x.Known<at&&x.Known>=at.AddDays(-730)&&x.WalletN>=wallet*.5&&x.WalletN<=wallet*2&&x.WalletS>=wallet*.5&&x.WalletS<=wallet*2)
   .GroupBy(x=>x.Entry).Select(g=>g.OrderBy(x=>Math.Max(Math.Abs(Math.Log(x.WalletN/wallet)),Math.Abs(Math.Log(x.WalletS/wallet)))).ThenBy(x=>x.Known).ThenBy(x=>x.Normal).ThenBy(x=>x.Stress).First()).OrderBy(x=>x.Known).ThenBy(x=>x.Entry).TakeLast(32).ToArray();
  if(a.Length<8)return null;
  double Lower(bool stress){var v=a.Select(x=>Math.Log(1+(stress?x.Stress:x.Normal))).ToArray();double m=v.Average();return m-1.5*Math.Sqrt(v.Sum(x=>(x-m)*(x-m))/(v.Length-1)/v.Length);}
  double z=Math.Min(Lower(false),Lower(true));return double.IsFinite(z)&&z>0?z:null;
 }
 public string? Select(DateTime at,double wallet,bool idle,bool nativeGrowth,bool seedSignal,IEnumerable<Candidate> candidates){
  if(!enabled||!idle||nativeGrowth||seedSignal)return null;
  var a=new List<(Candidate C,double S)>();
  foreach(var c in candidates){checks++;if(scoped.TryGetValue((c.Symbol,c.Side,c.Origin),out var evidence)&&Score(evidence,at,c,wallet) is double s)a.Add((c,s));}
  var winner=a.OrderByDescending(x=>x.S).ThenBy(x=>x.C.Symbol,StringComparer.Ordinal).ThenBy(x=>x.C.Origin,StringComparer.Ordinal).FirstOrDefault();
  if(winner.C==null)return null;
  permits++;return winner.C.Symbol;
 }
 public void Finish(){if(enabled)Console.Error.WriteLine($"CP212_ADMISSION checks={checks} permits={permits} rows={rows.Length}");}
 public static void SelfTest(){
  var t=DateTime.UnixEpoch.AddDays(20000);var c=new Candidate("XAUUSD",1,"CORE");
  var a=Enumerable.Range(1,8).Select(i=>new Pair(c.Symbol,c.Side,c.Origin,t.AddDays(-i-1),t.AddDays(-i),.03,.02,100,100)).ToArray();
  int n=0;void T(bool x,string name){if(!x)throw new Exception("CP212_TEST "+name);n++;Console.WriteLine("PASS "+name);}
  T(Score(a,t,c,100)>0,"positive paired edge");
  T(Score(a.Take(7),t,c,100)==null,"sparse");
  T(Score(a.Take(4).Concat(a.Take(4)),t,c,100)==null,"duplicate entry");
  T(Score(a,t,c,1000)==null,"wallet scope");
  T(Score(a,t,c with{Origin="OTHER"},100)==null,"origin scope");
  T(Score(a,t,c with{Side=-1},100)==null,"side scope");
  T(Score(a,t,c with{Symbol="EURUSD"},100)==null,"symbol scope");
  T(Score(a.Select(x=>x with{Stress=-.02}),t,c,100)==null,"cost disagreement");
  T(Score(a.Select(x=>x with{Known=t}),t,c,100)==null,"same time excluded");
  T(Score(a.Append(a[0] with{Entry=t,Known=t.AddDays(1),Normal=-.99,Stress=-.99}),t,c,100)==Score(a,t,c,100),"future perturbation");
  T(Score(a.Select(x=>x with{Entry=x.Entry.AddDays(-1000),Known=x.Known.AddDays(-1000)}),t.AddDays(-1000),c,100)==Score(a,t,c,100),"calendar translation");
  Console.WriteLine($"CP212E PASS {n}/11");
 }
}
