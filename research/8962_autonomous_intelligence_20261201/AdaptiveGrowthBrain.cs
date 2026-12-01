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
 sealed record Market(DateTime Available,int Regime,double Novelty);
 sealed record Decision(DateTime Day,string Symbol,int Regime,double Novelty,int Count,DateTime LastClosed,double Short,double Long,bool Decay,double Scale,int Config);
 sealed record Admission(DateTime At,string Symbol,double Drawdown,double Scale,int State,bool Allowed);
 sealed class State {public int Mode,Good,Probation;public DateTime LastDay=DateTime.MinValue,LastEvidence=DateTime.MinValue;}
 static readonly Dictionary<(string,DateTime),Decision> daily=new();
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
   z.Add(new(a.At.AddDays(1),regime,novel));trend.Add(t);vol.Add(v);ret.Add(r);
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
  daily.Clear();states.Clear();admissions.Clear();peak=100;dd=0;halted=false;observedDay=DateTime.MinValue;folder=Path.GetDirectoryName(output);
  if(!Enabled)return;
  var stop=new[]{new DateTime(year,12,31,0,0,0,DateTimeKind.Utc),x.Rows[^1].At,e.Rows[^1].At,b.Rows[^1].At}.Min();
  var xi=xt.Signals.Values.Select(v=>(X.Signal)v.Signal).Where(v=>v.AtUtc<=stop).Select(v=>{
   var c=EntryFamilies.XauContract(RP.X(X.FrozenContract.Xau),v.Origin,v.Side);
   return new Idea(v.AtUtc,v.Side,v.Atr,v.Anchor,c.StopAtrMultiplier,c.TargetR,c.HoldMinutes);});
  var ei=et.Signals.Values.Select(v=>(E.Signal)v.Signal).Where(v=>v.AtUtc<=stop).Select(v=>new Idea(v.AtUtc,v.Side,v.Distance,0,RP.C.EurStop,RP.C.EurTarget,240));
  var bi=bt.Values.Where(v=>v.At<=stop).Select(v=>new Idea(v.At,v.Side,v.Atr,0,v.Side>0?RP.C.BtcBuyStop:RP.C.BtcSellStop,v.Origin==EntryFamilies.BtcH4Compress32?8:v.Side>0?RP.C.BtcBuyTarget:RP.C.BtcSellTarget,(int)((v.Side>0?RP.C.BtcBuyHours:RP.C.BtcSellHours)*60)));
  BuildOne(x,xi,"XAUUSD",stop);BuildOne(e,ei,"EURUSD",stop);BuildOne(b,bi,"BTCUSD",stop);
  File.WriteAllText(Path.Combine(folder!,"growth_brain_daily.json"),JsonSerializer.Serialize(daily.Values.OrderBy(x=>x.Day).ThenBy(x=>x.Symbol,StringComparer.Ordinal)));
 }
 public static void Observe(DateTime at,double equity,bool growth){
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
