using System;
using System.Linq;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using Rizan.V5;
using Rizan.Portfolio;
using C=ResearchShadowRouter.Candidate;
using E=Rizan.Portfolio.Eur;

// Native research adapter. Generates optional new signal families and selects
// among candidates before existing portfolio/broker gates. Shadow R is a
// single-position approximation; not the native basket P&L.
static class CausalFamilyRouter {
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_V5_CAUSAL_ROUTER")=="1";
 public static bool ChampionPlus=>Enabled&&Environment.GetEnvironmentVariable("RESEARCH_V5_CAUSAL_CHAMPION_PLUS")=="1";
 public static bool EurEnabled=>ChampionPlus&&Environment.GetEnvironmentVariable("RESEARCH_V5_CAUSAL_EUR")=="1";
 static readonly Dictionary<DateTime,string> eurOrigins=new();
 public static string EurOrigin(DateTime at)=>eurOrigins.GetValueOrDefault(at,"GUARD47");
 public static bool Expanded=>Enabled&&Environment.GetEnvironmentVariable("RESEARCH_V5_CAUSAL_EXPANDED")=="1";
 sealed record Audit(DateTime At,string Family,int Side,MarketRegime? Regime,bool Stress,FamilyScore Score,bool Selected);
 static List<CompletedDay> Days(Data d){
  var days=new List<CompletedDay>();
  DateTime day=DateTime.MinValue;double o=0,h=0,l=0,c=0;int count=0;
  foreach(var r in d.Rows){
   if(r.At.Date!=day){
    if(count>0)days.Add(new(day,o,h,l,c,count));
    day=r.At.Date;o=r.Open;h=r.High;l=r.Low;c=r.Close;count=1;
   }else{h=Math.Max(h,r.High);l=Math.Min(l,r.Low);c=r.Close;count++;}
  }
  if(count>0)days.Add(new(day,o,h,l,c,count));
  return days;
 }
 public static void Expand(Data d,List<C> candidates){
  if(!Expanded)return;
  var raw=d.Rows.Where(r=>r.At.Year>=2018).Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close)).ToList();
  void Generate(int tf,int look){
   var bars=BtcCore.Aggregate(raw,tf);double atr=0;
   for(int i=0;i<bars.Count;i++){
    var b=bars[i];double pc=i==0?b.Open:bars[i-1].Close;
    double tr=Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
    atr=i==0?tr:atr+(tr-atr)/14;
    var at=b.At.AddMinutes(tf);
    if(i<Math.Max(look,80)||b.Count!=tf||atr<=0||at.Year<2019||at.Hour<4||at.Hour>=17||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday)continue;
    double hi=double.NegativeInfinity,lo=double.PositiveInfinity;
    for(int j=i-look;j<i;j++){hi=Math.Max(hi,bars[j].High);lo=Math.Min(lo,bars[j].Low);}
    if(tf==240){
     if(b.Close<lo-.025*atr&&b.Close<b.Open)candidates.Add(new(at,"V5_XAU_H4_BEAR24",-1,atr,1.5,2.5,1440));
     if(b.Close>hi+.025*atr&&b.Close>b.Open)candidates.Add(new(at,"V5_XAU_H4_RECOVERY",1,atr,1.5,3,1440));
    }else{
     if(b.Low<lo-.05*atr&&b.Close>lo+.05*atr&&b.Close>b.Open)candidates.Add(new(at,"V5_XAU_H2_RANGE_SWEEP",1,atr,1.5,2,720));
     if(b.High>hi+.05*atr&&b.Close<hi-.05*atr&&b.Close<b.Open)candidates.Add(new(at,"V5_XAU_H2_RANGE_SWEEP",-1,atr,1.5,2,720));
    }
   }
  }
  Generate(240,24);Generate(120,16);
 }
 public static List<C> AddChallengers(Data data,List<C> champion,bool btc){
  if(!ChampionPlus||!Expanded||btc)return champion;
  var extra=new List<C>();Expand(data,extra);
  var occupied=champion.Select(x=>x.At).ToHashSet();
  return champion.Concat(Select(data,extra,false).Where(x=>!occupied.Contains(x.At))).OrderBy(x=>x.At).ToList();
 }
 public static Tape AttachEur(Data d,Tape primary){
  eurOrigins.Clear();if(!EurEnabled)return primary;
  var candidates=new List<C>();
  var raw=d.Rows.Where(r=>r.At.Year>=2018).Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close)).ToList();
  var bars=BtcCore.Aggregate(raw,60);double atr=0;
  for(int i=0;i<bars.Count;i++){
   var b=bars[i];double pc=i==0?b.Open:bars[i-1].Close;
   double tr=Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
   atr=i==0?tr:atr+(tr-atr)/14;var at=b.At.AddHours(1);
   if(i<80||b.Count!=60||atr<=0||at.Year<2019||at.Hour<7||at.Hour>=15||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday)continue;
   double hi=double.NegativeInfinity,lo=double.PositiveInfinity;
   for(int k=i-20;k<i;k++){hi=Math.Max(hi,bars[k].High);lo=Math.Min(lo,bars[k].Low);}
   double dist=Math.Clamp(2*atr,.0005,.006);
   if(b.Close>hi+.05*atr&&b.Close>b.Open)candidates.Add(new(at,"V5_EUR_H1_BULL20",1,dist,RP.C.EurStop,RP.C.EurTarget,240));
   if(b.Close<lo-.05*atr&&b.Close<b.Open)candidates.Add(new(at,"V5_EUR_H1_BEAR20",-1,dist,RP.C.EurStop,RP.C.EurTarget,240));
   if(b.Low<lo-.05*atr&&b.Close>lo+.05*atr&&b.Close>b.Open)candidates.Add(new(at,"V5_EUR_H1_RANGE_SWEEP",1,dist,RP.C.EurStop,RP.C.EurTarget,240));
   if(b.High>hi+.05*atr&&b.Close<hi-.05*atr&&b.Close<b.Open)candidates.Add(new(at,"V5_EUR_H1_RANGE_SWEEP",-1,dist,RP.C.EurStop,RP.C.EurTarget,240));
  }
  var selected=SelectSymbol(d,candidates,"EURUSD");
  var ordered=primary.Signals.OrderBy(x=>x.Key).ToArray();int j=-1;
  var merged=new Dictionary<DateTime,SignalPoint>(primary.Signals);
  foreach(var c in selected){
   while(j+1<ordered.Length&&ordered[j+1].Key<c.At)j++;
   if(j<0||c.At-ordered[j].Key>TimeSpan.FromDays(7)||merged.ContainsKey(c.At))continue;
   int i=d.Lower(c.At);if(i>=d.Rows.Length||d.Rows[i].At!=c.At)continue;
   // AsiaExtra is reused solely as incumbent 0.1 requested-risk probation.
   // The most recent prior original virtual-state snapshot is used, never
   // a future signal's fast/slow state. Approximation, not original EUR parity.
   var p=ordered[j].Value;
   merged[c.At]=new(new E.Signal(c.At,c.Side,c.Atr,0,0,true),p.Fast,p.Slow);
   eurOrigins[c.At]=c.Origin;
  }
  Console.WriteLine("V5_CAUSAL_EUR_ATTACHED "+eurOrigins.Count);
  return new(merged,primary.Confirmations);
 }
 static (DateTime Closed,double R)? Outcome(Data d,C a,string symbol,int cost){
  bool btc=symbol=="BTCUSD",eur=symbol=="EURUSD";
  int i=d.Lower(a.At);
  if(i>=d.Rows.Length||d.Rows[i].At!=a.At||a.Atr<=0||!double.IsFinite(a.Atr))return null;
  var first=d.Rows[i];double spread=btc?first.Open*.001:Math.Max(0,first.Spread);
  double slip=(btc?first.Open*.0001:eur?.00001:.10)*cost,fee=(btc?first.Open*.001:eur?.00006:.12)*cost;
  double entry=first.Open+(a.Side>0?spread*cost:0)+a.Side*slip,dist=Math.Max(btc||eur?0:.5,a.Sl*a.Atr);
  if(!double.IsFinite(entry)||!double.IsFinite(dist)||entry<=0||dist<=0)return null;
  double stop=entry-a.Side*dist,tp=entry+a.Side*dist*a.Tp,last=entry;
  var deadline=a.At.AddMinutes(a.Hold);if(!btc&&a.At.Date.AddHours(20).AddMinutes(eur?0:-1)<deadline)deadline=a.At.Date.AddHours(20).AddMinutes(eur?0:-1);
  for(int k=i;k<d.Rows.Length;k++){
   var r=d.Rows[k];double sh=a.Side<0?(btc?r.Open*.001:Math.Max(0,r.Spread))*cost:0;
   double o=r.Open+sh,lo=r.Low+sh,hi=r.High+sh;double? q=null;
   if(btc&&(r.At.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||r.At.DayOfWeek==DayOfWeek.Friday&&r.At.Hour>=22))q=last;
   else if(a.Side*(o-stop)<=0)q=o;
   else if(a.Side*(o-tp)>=0)q=tp;
   else if(r.At>=deadline)q=o;
   else if(a.Side*((a.Side==1?lo:hi)-stop)<=0)q=stop;
   else if(a.Side*((a.Side==1?hi:lo)-tp)>=0)q=tp;
   if(q.HasValue){double swap=btc?entry*.0003*Math.Max(0,(r.At-a.At).TotalDays)*cost:0;
    return (r.At.AddMinutes(1),(a.Side*(q.Value-entry)-slip-fee-swap)/(dist+slip+fee));}
   last=r.Close+sh;
  }
  return null;
 }
 public static List<C> Select(Data d,List<C> candidates,bool btc)=>SelectSymbol(d,candidates,btc?"BTCUSD":"XAUUSD");
 static List<C> SelectSymbol(Data d,List<C> candidates,string symbol){
  var regimes=CausalRegime.Build(Days(d));
  var history=new List<FamilyEvidence>();var result=new List<C>();var audit=new List<Audit>();
  // Each candidate (selected or not) is shadowed. Future-computed outcomes are
  // never scored until both cost arms have closed strictly before decision.
  foreach(var group in candidates.OrderBy(x=>x.At).ThenBy(x=>x.Origin,StringComparer.Ordinal).ThenBy(x=>x.Side).GroupBy(x=>x.At)){
   var at=group.Key;var m=CausalRegime.At(regimes,at);
   var scored=group.Select(c=>(C:c,S:CausalFamilySelector.Score(CausalFamilyRegistry.Get(symbol,c.Origin),m,c.Side,at,history))).ToList();
   var winner=scored.Where(x=>x.S.Eligible).OrderByDescending(x=>x.S.Score).ThenBy(x=>x.C.Origin,StringComparer.Ordinal).ThenBy(x=>x.C.Side).FirstOrDefault();
   if(winner.C!=null)result.Add(winner.C);
   foreach(var z in scored){
    var c=z.C;audit.Add(new(at,c.Origin,c.Side,m?.Regime,m?.Stress??false,z.S,winner.C==c));
    if(m==null||CausalFamilyRegistry.Get(symbol,c.Origin)==null)continue;
    var n=Outcome(d,c,symbol,1);var s=Outcome(d,c,symbol,2);
    if(n.HasValue&&s.HasValue){var x=n.Value;var y=s.Value;history.Add(new(c.Origin,m.Regime,c.Side,c.At,x.Closed>y.Closed?x.Closed:y.Closed,x.R,y.R));}
   }
  }
  string? folder=Environment.GetEnvironmentVariable("RESEARCH_V5_CAUSAL_AUDIT_DIR");
  if(!string.IsNullOrWhiteSpace(folder)){Directory.CreateDirectory(folder);File.WriteAllText(Path.Combine(folder,symbol+"_regimes.json"),JsonSerializer.Serialize(regimes));File.WriteAllText(Path.Combine(folder,symbol+"_decisions.json"),JsonSerializer.Serialize(audit));}
  Console.WriteLine("V5_CAUSAL_ROUTER "+symbol+" candidates="+candidates.Count+" selected="+result.Count+" paired_shadows="+history.Count);
  return result;
 }
}
