using System.Text.Json;
using Rizan.Portfolio;
using X=Rizan.Portfolio.Xau;
using E=Rizan.Portfolio.Eur;

// Research-only. The frozen incumbent, add-on signal router and existing exits
// remain intact. Independent M1 single-position shadows approximate edge;
// they are NOT full independent native queue/basket executions.
static class AdaptiveGrowthBrain {
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_GROWTH_BRAIN")=="1";
 static bool Retention=>Environment.GetEnvironmentVariable("RESEARCH_GROWTH_BRAIN_RETENTION")=="1";
 sealed record Idea(DateTime At,int Side,double Atr,double Anchor,double Stop,double Target,int Hold);
 sealed record Evidence(DateTime Entry,DateTime Closed,double Normal,double Stress);
 sealed record MarketDay(DateTime At,double High,double Low,double Close);
 sealed record Market(DateTime Available,int Regime,double Novelty,double Trend=0,double Volatility=0,double Return=0);
 sealed record Decision(DateTime Day,string Symbol,int Regime,double Novelty,int Count,DateTime LastClosed,double Short,double Long,bool Decay,double Scale,int Config);
 sealed record Admission(DateTime At,string Symbol,double Drawdown,double Scale,int State,bool Allowed);
 sealed class State {public int Mode,Good,Probation;public DateTime LastDay=DateTime.MinValue,LastEvidence=DateTime.MinValue;}
 static readonly Dictionary<(string,DateTime),Decision> daily=new();
 public static bool HybridEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP198_HYBRID")=="1";
 static long hybridChecks,hybridPermits;
 static bool Opportunity(double? g,double? s)=>g.HasValue&&s.HasValue&&double.IsFinite(g.Value)&&double.IsFinite(s.Value)&&g.Value>0&&g.Value>s.Value;
 sealed record NativePair(DateTime At,DateTime Known,int Side,string Contract,double N,double S,double WalletN,double WalletS,int Start);
 static NativePair[] nativePairs=Array.Empty<NativePair>();
 static List<Market> nativeMarket=new();
 static int NativeRegime(DateTime at){
  int lo=0,hi=nativeMarket.Count;
  while(lo<hi){int mid=lo+(hi-lo)/2;if(nativeMarket[mid].Available<=at)lo=mid+1;else hi=mid;}
  return lo==0?int.MinValue:nativeMarket[lo-1].Trend>.5?1:nativeMarket[lo-1].Trend<-.5?-1:0;
 }
 static void LoadNativePairs(Data e){
  nativePairs=Array.Empty<NativePair>();nativeMarket=new();
  if(!HybridEnabled)return;
  string path=Environment.GetEnvironmentVariable("CP198_NATIVE_FILE")??throw new Exception("CP198B_REFERENCE_REQUIRED");
  DateTime T(string a)=>DateTimeOffset.Parse(a,System.Globalization.CultureInfo.InvariantCulture).UtcDateTime;
  double D(string a)=>double.Parse(a,System.Globalization.CultureInfo.InvariantCulture);
  var rows=new List<NativePair>();
  foreach(var line in File.ReadLines(path).Skip(1)){
   var v=line.Split(',');if(v.Length!=11)throw new Exception("CP198B_REFERENCE_COLUMNS");
   if(v[0]!="G"||v[1]!="EURUSD")continue;
   var r=new NativePair(T(v[3]),T(v[4]),int.Parse(v[2]),v[9],D(v[5]),D(v[6]),D(v[7]),D(v[8]),int.Parse(v[10]));
   if(r.Known<r.At||r.Side is not (1 or -1)||r.Contract is not ("CORE" or "ASIA")||!double.IsFinite(r.N)||!double.IsFinite(r.S)||r.N<=-1||r.S<=-1||!double.IsFinite(r.WalletN)||!double.IsFinite(r.WalletS)||r.WalletN<=0||r.WalletS<=0)throw new Exception("CP198B_BAD_NATIVE_PAIR");
   rows.Add(r);
  }
  nativePairs=rows.ToArray();nativeMarket=MarketHistory(e);
 }
 static bool NativeOpportunity(IEnumerable<NativePair> history,DateTime at,int side,string contract,double wallet,Func<DateTime,int> regime){
  if(!double.IsFinite(wallet)||wallet<=0)return false;
  int current=regime(at);if(current==int.MinValue)return false;
  var rows=history.Where(r=>r.Known<at&&r.Known>=at.AddDays(-730)&&r.Side==side&&r.Contract==contract&&r.WalletN>=wallet*.5&&r.WalletN<=wallet*2&&r.WalletS>=wallet*.5&&r.WalletS<=wallet*2&&regime(r.At)==current)
    .GroupBy(r=>r.At).Select(g=>g.OrderBy(r=>Math.Max(Math.Abs(Math.Log(r.WalletN/wallet)),Math.Abs(Math.Log(r.WalletS/wallet)))).ThenBy(r=>r.Known).ThenBy(r=>r.Start).First()).OrderBy(r=>r.Known).TakeLast(32).ToArray();
  if(rows.Length<8)return false;
  double Lower(bool stress){var a=rows.Select(r=>Math.Log(1+(stress?r.S:r.N))).ToArray();double m=a.Average();return m-1.5*Math.Sqrt(a.Sum(v=>(v-m)*(v-m))/(a.Length-1)/a.Length);}
  return Lower(false)>0&&Lower(true)>0;
 }
 public static bool HybridOpportunity(string symbol,DateTime at,int side,string contract,double wallet){
  if(!HybridEnabled||symbol!="EURUSD")return false;
  hybridChecks++;
  bool ok=NativeOpportunity(nativePairs,at,side,contract,wallet,NativeRegime);
  if(ok)hybridPermits++;return ok;
 }
 public static object HybridAudit()=>new{Enabled=HybridEnabled,Checks=hybridChecks,Permits=hybridPermits,ReferenceRows=nativePairs.Length,Policy="native paired-cost exact EUR family, same regime, comparable wallet, matured evidence; original CAAE fallback"};
 public static void HybridSelfTest(){
  var t=DateTime.UnixEpoch.AddDays(10000);
  var a=Enumerable.Range(1,8).Select(i=>new NativePair(t.AddDays(-i-1),t.AddDays(-i),1,"CORE",.03,.02,100,100,2012)).ToArray();
  bool OK(IEnumerable<NativePair> x,double w=100,string c="CORE",Func<DateTime,int>? r=null)=>NativeOpportunity(x,t,1,c,w,r??(_=>1));
  if(!OK(a)||OK(a.Take(7))||OK(a.Take(4).Concat(a.Take(4)))||OK(a,1000)||OK(a,100,"ASIA")||OK(a.Select(x=>x with{S=-.01}))||OK(a.Select(x=>x with{Known=t}))||OK(a,100,"CORE",z=>z==t?1:0))throw new Exception("CP198B_NATIVE_OPPORTUNITY");
  Console.WriteLine("CP198B PASS native pair maturity, wallet, regime, cost agreement, exact family, duplicate and sparse guards");
 }
 public static bool DonorEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP182_DONOR")=="1";
 sealed record DonorRow(string Donor,int Side,int Regime,DateTime Entered,DateTime Known,double N,double S);
 static readonly Dictionary<(string,DateTime,int,string),double?> donorScores=new();
 public static bool ReferenceEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP187_REFERENCE")=="1";
 sealed record RefBasket(string Donor,DateTime At,string Symbol,int Side,DateTime Known,double N,double S);
 static readonly Dictionary<(string,DateTime,int,string),int> refVotes=new();
 static RefBasket[] reference=Array.Empty<RefBasket>();
 static void ReadReference(){
  var p=Environment.GetEnvironmentVariable("CP187_REFERENCE_FILE")??throw new Exception("CP187_MISSING_REFERENCE");
  reference=File.ReadLines(p).Skip(1).Select(line=>{
   var v=line.Split(',');
   if(v.Length!=8)throw new Exception("CP187_BAD_REFERENCE");
   DateTime Parse(string t)=>DateTimeOffset.Parse(t,System.Globalization.CultureInfo.InvariantCulture).UtcDateTime;
   double D(string t)=>double.Parse(t,System.Globalization.CultureInfo.InvariantCulture);
   var r=new RefBasket(v[0],Parse(v[1]),v[2],int.Parse(v[3]),Parse(v[4]),D(v[5]),D(v[6]));
   if((r.Donor!="S"&&r.Donor!="G")||(r.Side!=1&&r.Side!=-1)||r.Known<r.At||!double.IsFinite(r.N)||!double.IsFinite(r.S)||r.N<=-1||r.S<=-1)throw new Exception("CP187_INVALID_REFERENCE_ROW");
   return r;
  }).OrderBy(r=>r.Known).ToArray();
  if(reference.Select(r=>(r.Donor,r.At,r.Symbol,r.Side)).Distinct().Count()!=reference.Length)throw new Exception("CP187_DUPLICATE_REFERENCE");
 }
 static int ReferenceVote(DonorRow[] history,int side,int regime,DateTime at){
  var parent=history.Where(x=>x.Known<at&&x.Known>=at.AddDays(-730)&&x.Side==side).OrderBy(x=>x.Known).TakeLast(64).ToArray();
  var local=parent.Where(x=>x.Regime==regime).ToArray();
  var a=local.Length>=16?local:parent;
  if(a.Length<(local.Length>=16?16:32))return 0;
  (double Mean,double Se) Stats(bool stress){
   var v=a.Select(x=>Math.Log(1+(stress?x.S:x.N))).ToArray();
   var mean=v.Average();var se=Math.Sqrt(v.Sum(x=>(x-mean)*(x-mean))/(v.Length-1)/v.Length);
   return(mean,se);
  }
  var n=Stats(false);var z=Stats(true);
  bool localPositive=local.Length<4||(local.Average(x=>x.N)>0&&local.Average(x=>x.S)>0);
  bool localNegative=local.Length<4||(local.Average(x=>x.N)<0&&local.Average(x=>x.S)<0);
  if(localPositive&&n.Mean-n.Se>0&&z.Mean-z.Se>0)return 1;
  if(localNegative&&n.Mean+n.Se<0&&z.Mean+z.Se<0)return -1;
  return 0;
 }
 public static void ReferenceSelfTest(){
  var t=DateTime.UnixEpoch.AddDays(10000);
  var r=Enumerable.Range(1,16).Select(i=>new DonorRow("G",1,1,t.AddDays(-i-1),t.AddDays(-i),.02,.01)).ToArray();
  if(ReferenceVote(r,1,1,t)!=1)throw new Exception("CP187_POSITIVE");
  if(ReferenceVote(r.Select(x=>x with{N=-.02,S=-.01}).ToArray(),1,1,t)!=-1)throw new Exception("CP187_NEGATIVE");
  if(ReferenceVote(r,1,-1,t)!=0||ReferenceVote(r,-1,1,t)!=0)throw new Exception("CP187_SCOPE");
  if(ReferenceVote(r.Take(15).ToArray(),1,1,t)!=0)throw new Exception("CP187_SPARSE");
  if(ReferenceVote(r.Append(new DonorRow("G",1,1,t,t,-.99,-.99)).ToArray(),1,1,t)!=1)throw new Exception("CP187_SAME_TIME");
  if(ReferenceVote(r.Append(new DonorRow("G",1,1,t,t.AddDays(1),-.99,-.99)).ToArray(),1,1,t)!=1)throw new Exception("CP187_FUTURE");
  if(ReferenceVote(r.Select(x=>x with{S=-.01}).ToArray(),1,1,t)!=0)throw new Exception("CP187_COST_DISAGREEMENT");
  Console.WriteLine("CP187 PASS 7 reference voting checks");
 }
 static double? DonorScore(DonorRow[] history,int side,int regime){
  var parent=history.Where(x=>x.Side==side).TakeLast(128).ToArray();
  if(parent.Length<16)return null;
  var local=parent.Where(x=>x.Regime==regime).TakeLast(64).ToArray();
  double U(DonorRow[] a,bool stress)=>a.Average(x=>Math.Log(Math.Max(.01,1+.02*(stress?x.S:x.N))));
  double w=local.Length/(local.Length+16d);
  double N=(1-w)*U(parent,false)+(local.Length==0?0:w*U(local,false));
  double S=(1-w)*U(parent,true)+(local.Length==0?0:w*U(local,true));
  return Math.Min(N,S);
 }
 static void BuildDonor(Data d,IEnumerable<Idea> growth,string symbol,int sid,DateTime stop){
  var m=MarketHistory(d);var rows=new List<DonorRow>();
 var refs=new List<DonorRow>();int ri=-1;
 if(ReferenceEnabled)foreach(var rr in reference.Where(r=>r.Symbol==symbol).OrderBy(r=>r.At)){
  while(ri+1<m.Count&&m[ri+1].Available<=rr.At)ri++;
  int reg=ri<0?0:m[ri].Trend>.5?1:m[ri].Trend<-.5?-1:0;
  refs.Add(new(rr.Donor,rr.Side,reg,rr.At,rr.Known,rr.N,rr.S));
 }
  var ideas=growth.Select(x=>(Donor:"G",Idea:x)).ToList();
  var cfg=SeedSettings.Current;
  if(cfg!=null&&sid<2){
   var modules=cfg.Modules?.ToDictionary(x=>x.Id);
   var root=Environment.GetEnvironmentVariable("SEED_DATA")!;
   using var br=new BinaryReader(File.OpenRead(Path.Combine(root,$"base{cfg.Base}_symbol{sid}.bin")));
   while(br.BaseStream.Position<br.BaseStream.Length){
    var at=DateTime.UnixEpoch.AddMinutes(br.ReadInt64());br.ReadInt32();int sym=br.ReadInt32(),side=br.ReadInt32(),trend=br.ReadInt32();double atr=br.ReadDouble(),anchor=br.ReadDouble();
    if(sym!=sid||at>stop||!double.IsFinite(atr)||atr<=0||(trend&(1<<cfg.Trend))==0||at.Hour>=20)continue;
    int sl=cfg.Sl,tp=cfg.Tp,hold=cfg.Hold;
    if(modules!=null){if(!modules.TryGetValue(trend>>8,out var mod))throw new Exception("CP182_UNKNOWN_SEED_CONTRACT");sl=mod.Sl;tp=mod.Tp;hold=mod.Hold;}
    ideas.Add(("S",new Idea(at,side,atr,anchor,new[]{.35,.75,1.25}[sl],new[]{1.5,2d,3d,4d,5d,8d}[tp],new[]{30,60,120,240,480}[hold])));
   }
  }
  int mi=-1,total=0;foreach(var g in ideas.OrderBy(x=>x.Idea.At).GroupBy(x=>x.Idea.At)){
   var at=g.Key;while(mi+1<m.Count&&m[mi+1].Available<=at)mi++;
   int regime=mi<0?0:m[mi].Trend>.5?1:m[mi].Trend<-.5?-1:0;
   var past=rows.Where(x=>x.Known<at&&x.Known>=at.AddDays(-730)).OrderBy(x=>x.Known).ToArray();
   foreach(var side in new[]{-1,1})foreach(var donor in new[]{"S","G"}){
  var own=past.Where(x=>x.Donor==donor).ToArray();
  donorScores[(symbol,at,side,donor)]=DonorScore(own,side,regime);
  if(CP214Enabled)cp214Votes[(symbol,at,side,donor)]=CP214Vote(own,side,regime,at);
  if(ReferenceEnabled){
    int vote=ReferenceVote(refs.Where(x=>x.Donor==donor).ToArray(),side,regime,at);
    if(vote!=0)refVotes[(symbol,at,side,donor)]=vote;
  }
 }
   foreach(var a in g){
    var n=Outcome(d,a.Idea,symbol,1);var z=Outcome(d,a.Idea,symbol,2);
    if(n.HasValue&&z.HasValue){var x=n.Value;var y=z.Value;rows.Add(new(a.Donor,a.Idea.Side,regime,at,x.Closed>y.Closed?x.Closed:y.Closed,x.R,y.R));total++;}
   }
  }
  Console.WriteLine($"CP182_DONOR {symbol} candidates={ideas.Count} paired={total} CP187_reference={refs.Count} positive_votes={refVotes.Count(x=>x.Key.Item1==symbol&&x.Value>0)} negative_votes={refVotes.Count(x=>x.Key.Item1==symbol&&x.Value<0)}");
 }
 public static bool CP214Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP214_SYMMETRIC")=="1";
 static readonly Dictionary<(string,DateTime,int,string),int> cp214Votes=new();
 static readonly Dictionary<string,int> cp214Counts=new();
 static int CP214Vote(DonorRow[] history,int side,int regime,DateTime at){
  var parent=history.Where(x=>x.Side==side&&x.Known<at&&x.Known>=at.AddDays(-730)).OrderBy(x=>x.Known).TakeLast(64).ToArray();
  var local=parent.Where(x=>x.Regime==regime).ToArray();
  var a=local.Length>=16?local:parent;
  if(a.Length<(local.Length>=16?16:32))return 0;
  (double Mean,double Se) Stats(bool stress){
   var v=a.Select(x=>Math.Log(Math.Max(.01,1+.02*(stress?x.S:x.N)))).ToArray();
   var mean=v.Average();return(mean,Math.Sqrt(v.Sum(x=>(x-mean)*(x-mean))/(v.Length-1)/v.Length));
  }
  var n=Stats(false);var z=Stats(true);
  if(n.Mean+n.Se<0&&z.Mean+z.Se<0)return -1;
  if(n.Mean-n.Se>0&&z.Mean-z.Se>0)return 1;
  return 0;
 }
 public static bool CP214Permit(string symbol,DateTime at,int side,string donor){
  if(!CP214Enabled)return false;
  int vote=cp214Votes.GetValueOrDefault((symbol,at,side,donor));
  string k=symbol+"_"+donor+"_"+(vote<0?"NEGATIVE":vote>0?"POSITIVE":"UNKNOWN");
  cp214Counts[k]=cp214Counts.GetValueOrDefault(k)+1;
  // Neutral retains native opportunity, not positive proof. Negative both-cost confidence vetoes only its own contract.
  return vote>=0;
 }
 public static object CP214Audit()=>new{Enabled=CP214Enabled,Decisions=cp214Counts,Policy="symmetric paired proxy veto; native risk; early growth before seed on flat portfolio"};
 public static void CP214SelfTest(){
  var t=DateTime.UnixEpoch.AddDays(10000);
  var r=Enumerable.Range(1,16).Select(i=>new DonorRow("G",1,1,t.AddDays(-i-1),t.AddDays(-i),1,.5)).ToArray();
  void Eq(int v,int expected,string name){if(v!=expected)throw new Exception("CP214_"+name);}
  Eq(CP214Vote(r,1,1,t),1,"positive");
  Eq(CP214Vote(r.Select(x=>x with{N=-1,S=-1}).ToArray(),1,1,t),-1,"negative");
  Eq(CP214Vote(r.Select(x=>x with{S=-1}).ToArray(),1,1,t),0,"cost_conflict");
  Eq(CP214Vote(r.Take(15).ToArray(),1,1,t),0,"sparse");
  Eq(CP214Vote(r,-1,1,t),0,"side");
  Eq(CP214Vote(r,1,-1,t),0,"regime_sparse");
  Eq(CP214Vote(r.Append(new DonorRow("G",1,1,t,t,-100,-100)).ToArray(),1,1,t),1,"same_time");
  Eq(CP214Vote(r.Append(new DonorRow("G",1,1,t,t.AddDays(1),-100,-100)).ToArray(),1,1,t),1,"future");
  Console.WriteLine("CP214 PASS 8 symmetric paired proxy tests");
 }
 public static bool DonorAllow(string symbol,DateTime at,int side,string donor){
  if(CP214Enabled)return CP214Permit(symbol,at,side,donor);
  if(HybridEnabled||!DonorEnabled)return true;
  if(ReferenceEnabled&&refVotes.TryGetValue((symbol,at,side,donor),out var vote))return vote>0;
  double? own=donorScores.GetValueOrDefault((symbol,at,side,donor));
  double? other=donorScores.GetValueOrDefault((symbol,at,side,donor=="S"?"G":"S"));
  // No blanket gate: unknown candidates retain native availability.
  // Mature negative evidence loses only to a mature positive alternative.
  return !(own.HasValue&&other.HasValue&&own.Value<0&&other.Value>0);
 }
 static readonly Dictionary<string,State> states=new();
 static readonly List<Admission> admissions=new();
 static readonly double[] scales={1,.975,.95,.90,.85};
 static double peak=100,dd;static bool halted;static string? folder;static DateTime observedDay=DateTime.MinValue;
 static double Median(double[] x){if(x.Length==0)return 0;Array.Sort(x);int i=x.Length/2;return x.Length%2==0?(x[i-1]+x[i])/2:x[i];}
 static double Robust(double value,List<double> past){
  var v=past.TakeLast(120).ToArray();if(v.Length<60)return 0;
  double m=Median(v),mad=Median(v.Select(x=>Math.Abs(x-m)).ToArray());
  return Math.Min(100,Math.Abs(value-m)/Math.Max(1e-8,1.4826*mad));
 }
 static List<Market> MarketHistory(Data d){
  var days=new List<MarketDay>();
  foreach(var r in d.Rows){DateTime t=r.At.Date;if(days.Count==0||days[^1].At!=t)days.Add(new(t,r.High,r.Low,r.Close));
   else{var a=days[^1];days[^1]=new(t,Math.Max(a.High,r.High),Math.Min(a.Low,r.Low),r.Close);}}
  var z=new List<Market>();var trend=new List<double>();var vol=new List<double>();var ret=new List<double>();double f=0,s=0,atr=0;
  for(int i=0;i<days.Count;i++){
   var a=days[i];double prev=i==0?a.Close:days[i-1].Close;
   double tr=Math.Max(a.High-a.Low,Math.Max(Math.Abs(a.High-prev),Math.Abs(a.Low-prev)));
   f=i==0?a.Close:f+2d/21*(a.Close-f);s=i==0?a.Close:s+2d/81*(a.Close-s);atr=i==0?tr:atr+2d/15*(tr-atr);
   if(atr<=0||a.Close<=0||prev<=0)continue;
   double t=(f-s)/atr,v=Math.Log(atr/a.Close),r=Math.Log(a.Close/prev),novel=Math.Max(Robust(t,trend),Math.Max(Robust(v,vol),Robust(r,ret)));
   var h=vol.TakeLast(120).OrderBy(x=>x).ToArray();bool stress=h.Length>=60&&v>h[(int)Math.Floor(.85*(h.Length-1))];
   int regime=i<79?0:stress?3:t>.5?1:t<-.5?-1:0;
   z.Add(new(a.At.AddDays(1),regime,novel,t,v,r));trend.Add(t);vol.Add(v);ret.Add(r);
  }return z;
 }
 static (DateTime Closed,double R)? Outcome(Data d,Idea a,string symbol,int cost){
  int i=d.Lower(a.At);if(i>=d.Rows.Length||d.Rows[i].At!=a.At||!double.IsFinite(a.Atr)||a.Atr<=0)return null;
  bool btc=symbol=="BTCUSD",xau=symbol=="XAUUSD";var first=d.Rows[i];
  double Spread(Row r)=>btc?Math.Max(.01,r.Open*.001):Math.Max(0,r.Spread);
  double slip=(btc?first.Open*.0001:xau?.1:.00001)*cost;
  double fee=(btc?first.Open*.001:xau?.12:.00006)*cost;
  double entry=first.Open+(a.Side>0?Spread(first)*cost:0)+a.Side*slip;
  double dist=xau?Math.Max(.5,Math.Max(a.Stop*a.Atr,a.Side*(entry-a.Anchor))):a.Stop*a.Atr;
  if(!double.IsFinite(dist)||dist<=0||entry<=0)return null;
  double stop=entry-a.Side*dist,target=entry+a.Side*dist*a.Target;
  DateTime deadline=a.At.AddMinutes(a.Hold);
  if(!btc){var dailyClose=a.At.Date.AddHours(20).AddMinutes(xau?-1:0);if(dailyClose<deadline)deadline=dailyClose;}
  double last=entry;
  for(int k=i;k<d.Rows.Length;k++){
   var r=d.Rows[k];double shift=a.Side<0?Spread(r)*cost:0,o=r.Open+shift,lo=r.Low+shift,hi=r.High+shift;double? quote=null;
   if(btc&&(r.At.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||r.At.DayOfWeek==DayOfWeek.Friday&&r.At.Hour>=22))quote=last;
   else if(a.Side*(o-stop)<=0)quote=o;
   else if(a.Side*(o-target)>=0)quote=target;
   else if(r.At>=deadline)quote=o;
   else if(a.Side*((a.Side==1?lo:hi)-stop)<=0)quote=stop;
   else if(a.Side*((a.Side==1?hi:lo)-target)>=0)quote=target;
   if(quote.HasValue){
    double swap=btc?entry*.0003*Math.Max(0,(r.At-a.At).TotalDays)*cost:0;
    return (r.At.AddMinutes(1),(a.Side*(quote.Value-entry)-slip-fee-swap)/(dist+slip+fee));
   }
   last=r.Close+shift;
  }return null;
 }
 // Censor unfinished pairs; all scores at day D use only pairs fully closed before D.
 static List<Evidence> BuildShadow(Data d,IEnumerable<Idea> ideas,string symbol){
  var v=new List<Evidence>();
  foreach(var a in ideas.OrderBy(x=>x.At)){
   var n=Outcome(d,a,symbol,1);var s=Outcome(d,a,symbol,2);
   if(n.HasValue&&s.HasValue){var x=n.Value;var y=s.Value;
    if(double.IsFinite(x.R)&&double.IsFinite(y.R))v.Add(new(a.At,x.Closed>y.Closed?x.Closed:y.Closed,x.R,y.R));}
  }return v.OrderBy(x=>x.Closed).ThenBy(x=>x.Entry).ToList();
 }
 static double Edge(IEnumerable<Evidence> h){
  var a=h.ToArray();return a.Length==0?0:Math.Min(a.Average(x=>x.Normal),a.Average(x=>x.Stress));
 }
 static double Utility(Evidence[] h,double scale,bool stress){
  double log=0,peak=0,dd=0;
  foreach(var p in h){double r=stress?p.Stress:p.Normal;log+=Math.Log(Math.Max(.01,1+.02*scale*r));peak=Math.Max(peak,log);dd=Math.Max(dd,1-Math.Exp(log-peak));}
  return log-1.5*dd;
 }
 static int SelectConfig(Evidence[] h){
  if(h.Length<60)return 0;
  var tr=h.TakeLast(60).Take(40).ToArray();var val=h.TakeLast(20).ToArray();int best=0;double score=0;
  for(int k=1;k<scales.Length;k++){
   double t=Math.Min(Utility(tr,scales[k],false)-Utility(tr,1,false),Utility(tr,scales[k],true)-Utility(tr,1,true));
   double v=Math.Min(Utility(val,scales[k],false)-Utility(val,1,false),Utility(val,scales[k],true)-Utility(val,1,true));
   double q=Math.Min(t,v);if(q>.002&&q>score){best=k;score=q;}
  }return best;
 }
 static Decision Evaluate(DateTime day,string symbol,Market m,IEnumerable<Evidence> prior){
  var h=prior.Where(x=>x.Closed<day).TakeLast(120).ToArray();
  double shortEdge=Edge(h.TakeLast(16)),longEdge=Edge(h.TakeLast(64));
  bool decay=h.Length>=32&&shortEdge<-.05&&shortEdge<longEdge-.15;
  int k=SelectConfig(h);double f=scales[k];
  // Conservative allocation: unused risk remains cash; never increase other symbols.
  if(decay||m.Novelty>=4||m.Regime==3)f=Math.Min(f,.95);
  if(decay&&(m.Novelty>=4||m.Regime==3))f=Math.Min(f,.90);
  return new(day,symbol,m.Regime,m.Novelty,h.Length,h.Length>0?h[^1].Closed:DateTime.MinValue,shortEdge,longEdge,decay,f,k);
 }
 static void BuildOne(Data d,IEnumerable<Idea> ideas,string symbol,DateTime stop){
  var market=MarketHistory(d);var shadow=BuildShadow(d,ideas,symbol);int m=-1,k=0;var past=new List<Evidence>();
  DateTime start=new(2012,1,1,0,0,0,DateTimeKind.Utc);
  for(var day=start;day<=stop.Date;day=day.AddDays(1)){
   while(m+1<market.Count&&market[m+1].Available<=day)m++;
   while(k<shadow.Count&&shadow[k].Closed<day)past.Add(shadow[k++]);
   var q=Evaluate(day,symbol,m>=0?market[m]:new Market(day,0,0),past);daily[(symbol,day)]=q;
  }
  Console.WriteLine("GROWTH_BRAIN "+symbol+" completed_paired_shadows="+shadow.Count+" decisions="+daily.Values.Count(x=>x.Symbol==symbol));
 }
 public static void Build(Data x,Data e,Data b,Tape xt,Tape et,Dictionary<DateTime,BtcSignal> bt,string output,int year){
  cp214Votes.Clear();cp214Counts.Clear();
  if(CP214Enabled&&(!DonorEnabled||ReferenceEnabled||HybridEnabled||Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")=="1"||Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW")==null||SeedSettings.Current==null))
   throw new Exception("CP214_REQUIRES_CAAE_SEED_AND_PAIRED_PROXY_ONLY");
  hybridChecks=hybridPermits=0;LoadNativePairs(e);refVotes.Clear();reference=Array.Empty<RefBasket>();if(ReferenceEnabled)ReadReference();donorScores.Clear();daily.Clear();states.Clear();admissions.Clear();peak=100;dd=0;halted=false;observedDay=DateTime.MinValue;folder=Path.GetDirectoryName(output);
  if(!Enabled&&!V3NativeAudit.Enabled&&!DonorEnabled)return;
  if(V3NativeAudit.Enabled)V3NativeAudit.Reset(output);
  var stop=new[]{new DateTime(year,12,31,0,0,0,DateTimeKind.Utc),x.Rows[^1].At,e.Rows[^1].At,b.Rows[^1].At}.Min();
  var xi=xt.Signals.Values.Select(v=>(X.Signal)v.Signal).Where(v=>v.AtUtc<=stop).Select(v=>{
   var c=EntryFamilies.XauContract(RP.X(X.FrozenContract.Xau),v.Origin,v.Side);
   return new Idea(v.AtUtc,v.Side,v.Atr,v.Anchor,c.StopAtrMultiplier,c.TargetR,c.HoldMinutes);});
  var ei=et.Signals.Values.Select(v=>(E.Signal)v.Signal).Where(v=>v.AtUtc<=stop).Select(v=>new Idea(v.AtUtc,v.Side,v.Distance,0,RP.C.EurStop,RP.C.EurTarget,240));
  var bi=bt.Values.Where(v=>v.At<=stop).Select(v=>new Idea(v.At,v.Side,v.Atr,0,v.Side>0?RP.C.BtcBuyStop:RP.C.BtcSellStop,v.Origin==EntryFamilies.BtcH4Compress32?8:v.Side>0?RP.C.BtcBuyTarget:RP.C.BtcSellTarget,(int)((v.Side>0?RP.C.BtcBuyHours:RP.C.BtcSellHours)*60)));
  if(V3NativeAudit.Enabled){BuildV3(x,xi,"XAUUSD",stop);BuildV3(e,ei,"EURUSD",stop);BuildV3(b,bi,"BTCUSD",stop);}
  if(DonorEnabled){BuildDonor(x,xi,"XAUUSD",1,stop);BuildDonor(e,ei,"EURUSD",0,stop);BuildDonor(b,bi,"BTCUSD",2,stop);}
  if(!Enabled)return;
  BuildOne(x,xi,"XAUUSD",stop);BuildOne(e,ei,"EURUSD",stop);BuildOne(b,bi,"BTCUSD",stop);
  File.WriteAllText(Path.Combine(folder!,"growth_brain_daily.json"),JsonSerializer.Serialize(daily.Values.OrderBy(x=>x.Day).ThenBy(x=>x.Symbol,StringComparer.Ordinal)));
 }
 static void BuildV3(Data d,IEnumerable<Idea> ideas,string symbol,DateTime stop){
  var source=ideas.ToArray();
  var rows=new List<V3NativeAudit.EvidencePoint>();
  foreach(var arm in new[]{"BASE","TARGET_UP","STOP_DOWN"}){
    var variant=source.Select(a=>arm=="TARGET_UP"?a with{Target=a.Target*1.15}:arm=="STOP_DOWN"?a with{Stop=a.Stop*.90}:a);
    foreach(var o in BuildShadow(d,variant,symbol))rows.Add(new(arm,o.Entry,o.Closed,o.Normal,o.Stress));
  }
  V3NativeAudit.Build(symbol,MarketHistory(d).Select(m=>new V3NativeAudit.MarketPoint(m.Available,m.Trend,m.Volatility,m.Return)),rows,stop);
 }
 public static void Observe(DateTime at,double equity,bool growth){
  V3NativeAudit.Observe(at,equity);
  if(!Enabled)return;if(!double.IsFinite(equity)||equity<=0){halted=true;return;}
  peak=Math.Max(peak,equity);dd=1-equity/peak;
  if(growth&&dd>=.59)halted=true; // absorbing, requires independent recertification
  if(growth&&observedDay!=at.Date){observedDay=at.Date;foreach(var symbol in new[]{"XAUUSD","EURUSD","BTCUSD"})Risk(symbol,at);}
 }
 static (double Risk,int Mode) Risk(string symbol,DateTime at){
  if(!Enabled)return (1,0);if(halted)return (0,3);
  if(!daily.TryGetValue((symbol,at.Date),out var q))return (0,2);
  if(!states.TryGetValue(symbol,out var s))states[symbol]=s=new State();
  if(s.LastDay!=at.Date){
   s.LastDay=at.Date;
   if(s.Mode==2){
    if(q.LastClosed>s.LastEvidence){s.LastEvidence=q.LastClosed;s.Good=q.Count>=32&&!q.Decay&&q.Short>.05&&q.Novelty<4&&q.Regime!=3?s.Good+1:0;}
    if(s.Good>=3){s.Mode=4;s.Probation=10;s.Good=0;}
   }else if(s.Mode==4){if(--s.Probation<=0)s.Mode=0;}
  }
  if(dd>=(Retention?.52:.48)&&q.Decay&&(!Retention||q.Long<0)&&(q.Regime==3||q.Novelty>=4)){if(s.Mode!=2){s.Mode=2;s.Good=0;s.LastEvidence=q.LastClosed;}}
  if(s.Mode==2)return (0,2);
  double f=q.Scale;
  if(Retention){
   // v2: require actual portfolio DD plus independent shadow warning.
   // Preserve healthy incumbent risk, no multiplier greater than one.
   bool warning=q.Decay||q.Regime==3||q.Novelty>=4;
   f=dd>=.45&&q.Decay?.95:dd>=.35&&warning?.975:1;
   if(dd>=.35&&q.Config>0&&warning)f=Math.Min(f,.975);
  }else if(dd>=.35)f=Math.Min(f,.95);
  if(s.Mode==4)f=Math.Min(f,Retention?.95:.85);
  return (f,s.Mode==4?4:f<1?1:0);
 }
 public static bool Allow(string symbol,DateTime at){
  if(!Enabled)return true;
  var (f,state)=Risk(symbol,at);admissions.Add(new(at,symbol,dd,f,state,f>0));return f>0;
 }
 public static double Factor(string symbol,DateTime at)=>Risk(symbol,at).Risk;
 public static void Finish(){
  V3NativeAudit.Finish();
  if(Enabled)File.WriteAllText(Path.Combine(folder!,"growth_brain_admissions.json"),JsonSerializer.Serialize(admissions));
 }
 public static void SelfTest(){
  var t=new DateTime(2020,1,1,0,0,0,DateTimeKind.Utc);var m=new Market(t,1,0);
  var h=Enumerable.Range(1,80).Select(i=>new Evidence(t.AddDays(-i-1),t.AddDays(-i),i<20?-.8:.5,i<20?-.9:.4)).OrderBy(x=>x.Closed).ToList();
  var a=Evaluate(t,"XAUUSD",m,h);
  h.Add(new(t,t.AddDays(1),100,100));h.Add(new(t.AddDays(-1),t,-100,-100));
  var b=Evaluate(t,"XAUUSD",m,h);
  if(a!=b||!a.Decay||a.Scale>.95||a.Scale<.85)throw new Exception("GROWTH_BRAIN_CAUSAL_TEST");
  Console.WriteLine("PASS growth brain future-closed evidence exclusion, edge decay and bounded allocation");
 }
}
