using System;
using System.Collections.Generic;
using System.Linq;

namespace Rizan.Shadow;

public enum Regime { Unknown, Bull, Bear, Range, Shock }
public enum Asset { Eur, Xau, Btc }
public enum Side { Buy=1, Sell=-1 }
public readonly record struct ModuleKey(string Module, Asset Asset, Side Side);
public sealed record ShadowResult(string Id, ModuleKey Key, Regime Regime, DateTime EntryUtc,
    DateTime ClosedUtc, DateTime AvailableUtc, double[] ReturnsR);
public sealed record RankConfig(int LookbackDays=180,int MinGlobal=24,int MinContext=8,
    double Shrink=12,double DownsidePenalty=.35,double ContextWeight=.65,double MinScore=0,
    double MinProfitFactor=1.05,double WarmRiskScale=.25);
public sealed record RankResult(double Score,double WorstProfitFactor,int GlobalSamples,int ContextSamples,
    double RiskScale,bool Allowed,bool Warmup);
public sealed class AdaptiveRanker {
 readonly RankConfig cfg;
 readonly Dictionary<ModuleKey,List<ShadowResult>> history=new();
 readonly HashSet<string> ids=new(StringComparer.Ordinal);
 DateTime clock=DateTime.MinValue;
 public AdaptiveRanker(RankConfig cfg){
  this.cfg=cfg;
  if(cfg.LookbackDays<1||cfg.MinGlobal<1||cfg.MinContext<1||cfg.Shrink<0||
     cfg.ContextWeight<0||cfg.ContextWeight>1||cfg.WarmRiskScale<0||cfg.WarmRiskScale>1||
     cfg.DownsidePenalty<0||cfg.MinProfitFactor<0||
     !new[]{cfg.Shrink,cfg.ContextWeight,cfg.WarmRiskScale,cfg.DownsidePenalty,cfg.MinProfitFactor,cfg.MinScore}.All(double.IsFinite))
   throw new ArgumentException("INVALID_RANK_CONFIG");
 }
 static void Utc(DateTime t){if(t.Kind!=DateTimeKind.Utc)throw new ArgumentException("UTC_REQUIRED");}
 public void Publish(DateTime now,ShadowResult r){
  Utc(now);Utc(r.EntryUtc);Utc(r.ClosedUtc);Utc(r.AvailableUtc);
  if(now<clock||r.EntryUtc>r.ClosedUtc||r.ClosedUtc>r.AvailableUtc||r.AvailableUtc>now||
     string.IsNullOrWhiteSpace(r.Id)||string.IsNullOrWhiteSpace(r.Key.Module)||!Enum.IsDefined(r.Key.Asset)||
     !Enum.IsDefined(r.Key.Side)||!Enum.IsDefined(r.Regime)||r.ReturnsR.Length!=4||!r.ReturnsR.All(double.IsFinite))
   throw new ArgumentException("INVALID_OR_FUTURE_RESULT");
  if(!ids.Add(r.Id))throw new ArgumentException("DUPLICATE_RESULT");
  if(!history.TryGetValue(r.Key,out var h))history[r.Key]=h=new();
  h.Add(r with {ReturnsR=(double[])r.ReturnsR.Clone()});clock=now;
 }
 public RankResult Evaluate(DateTime now,ModuleKey k,Regime regime,bool incumbent){
  Utc(now);if(now<clock)throw new ArgumentException("RANK_CLOCK_REWIND");clock=now;
  if(regime==Regime.Unknown||regime==Regime.Shock)return new(0,0,0,0,0,false,false);
  var h=history.GetValueOrDefault(k);
  var g=(h??new()).Where(x=>x.AvailableUtc<now&&x.ClosedUtc>=now.AddDays(-cfg.LookbackDays)).ToArray();
  var c=g.Where(x=>x.Regime==regime).ToArray();
  if(g.Length<cfg.MinGlobal)return new(0,0,g.Length,c.Length,incumbent?cfg.WarmRiskScale:0,incumbent&&cfg.WarmRiskScale>0,true);
  (double score,double pf) Metric(ShadowResult[] a,int i){
   double sum=0,down=0,gain=0,loss=0;
   foreach(var x in a){double v=x.ReturnsR[i];sum+=v;if(v>0)gain+=v;else{loss-=v;down+=v*v;}}
   double n=a.Length+cfg.Shrink;
   return (sum/n-cfg.DownsidePenalty*Math.Sqrt(down/n),(gain+1)/(loss+1));
  }
  double score=double.PositiveInfinity,pf=double.PositiveInfinity;
  double w=c.Length>=cfg.MinContext?cfg.ContextWeight:0;
  for(int i=0;i<4;i++){
   var a=Metric(g,i);var b=w>0?Metric(c,i):a;
   score=Math.Min(score,(1-w)*a.score+w*b.score);
   pf=Math.Min(pf,(1-w)*a.pf+w*b.pf);
  }
  bool ok=score>cfg.MinScore&&pf>=cfg.MinProfitFactor;
  return new(score,pf,g.Length,c.Length,ok?1:0,ok,false);
 }
}
public sealed record ModuleSpec(ModuleKey Key,double StopAtr,double TargetR,int HoldMinutes,
    double SizingReserve=.05,bool Incumbent=false);
public sealed record Signal(string Id,ModuleKey Key,DateTime At,DateTime AvailableUtc,Regime Regime,double Atr,double Anchor);
public sealed record MinuteBar(Asset Asset,DateTime At,DateTime AvailableUtc,double O,double H,double L,double C,double Spread);
public sealed record ShadowAudit(int Submitted,int Completed,int BusyRejected,int InvalidRejected,int Active,int Pending,
    int MissingEntryBars,int ProtectionCloses,int GappedBars);
public sealed class ShadowBook {
 sealed class Leg {
  public int Scenario;public DateTime Entry,Deadline,Exit;public double Price,Stop,Target,PerRisk,EntryFee,Return;
  public bool Closed;
 }
 sealed class Group {
  public required Signal S;public required ModuleSpec Spec;public Leg[] Legs=Array.Empty<Leg>();
 }
 readonly Dictionary<ModuleKey,ModuleSpec> specs;
 readonly Dictionary<ModuleKey,Group> active=new();
 readonly Dictionary<ModuleKey,DateTime> cool=new();
 readonly Dictionary<Asset,DateTime> lastBar=new();
 readonly HashSet<string> ids=new(StringComparer.Ordinal);
 int submitted,completed,busy,invalid,missing,protect,gaps;DateTime clock=DateTime.MinValue;
 public ShadowBook(IEnumerable<ModuleSpec> modules){
  specs=modules.ToDictionary(x=>x.Key);
  foreach(var m in specs.Values)if(string.IsNullOrWhiteSpace(m.Key.Module)||!Enum.IsDefined(m.Key.Asset)||!Enum.IsDefined(m.Key.Side)||
    !double.IsFinite(m.StopAtr)||m.StopAtr<=0||!double.IsFinite(m.TargetR)||m.TargetR<=0||
    m.HoldMinutes<1||!double.IsFinite(m.SizingReserve)||m.SizingReserve<0||m.SizingReserve>.15)
     throw new ArgumentException("INVALID_MODULE");
 }
 static void Utc(DateTime t){if(t.Kind!=DateTimeKind.Utc)throw new ArgumentException("UTC_REQUIRED");}
 public bool Submit(DateTime now,Signal s){
  Utc(now);Utc(s.At);Utc(s.AvailableUtc);
  if(now<clock||s.At!=now||s.AvailableUtc>now||s.At.Hour>=20||s.At.Ticks%TimeSpan.TicksPerMinute!=0||
     !specs.TryGetValue(s.Key,out var m)||!double.IsFinite(s.Atr)||s.Atr<=0||
     !double.IsFinite(s.Anchor)||s.Anchor<=0||!Enum.IsDefined(s.Regime)||string.IsNullOrWhiteSpace(s.Id)||
     (lastBar.TryGetValue(s.Key.Asset,out var prev)&&prev>=s.At))
    throw new ArgumentException("INVALID_OR_LATE_SIGNAL");
  if(!ids.Add(s.Id))throw new ArgumentException("DUPLICATE_SIGNAL");clock=now;
  if(active.ContainsKey(s.Key)||cool.GetValueOrDefault(s.Key)>now){busy++;return false;}
  active[s.Key]=new(){S=s,Spec=m};submitted++;return true;
 }
 static double Slip(Asset a,double price,int cost)=>cost*(a==Asset.Eur?.00001:a==Asset.Xau?.05:price*.0001);
 static double Fee(Asset a,double price,int cost)=>cost*(a==Asset.Eur?.00003:a==Asset.Xau?.03:price*.0005);
 static double MinDist(Asset a)=>a==Asset.Eur?.00005:a==Asset.Xau?.5:1;
 // Matches the deterministic V8 A/B path (not observed broker ticks).
 static double Px(MinuteBar b,int sec,int scenario){
  ulong key=unchecked((ulong)b.At.Ticks/600000000UL);key^=key>>17;key*=0xed5ad4bbUL;
  bool lowFirst=((key^(scenario<2?0UL:1UL))&1)==0;double f=lowFirst?b.L:b.H,g=lowFirst?b.H:b.L;
  return sec<=20?b.O+(f-b.O)*sec/20d:sec<=40?f+(g-f)*(sec-20)/20d:g+(b.C-g)*(sec-40)/19d;
 }
 static double Funding(Asset a,double px,int cost,double minutes)=>a==Asset.Btc?px*.0003*cost*minutes/1440:0;
 void Close(Group g,Leg l,MinuteBar b,int sec){
  int cost=l.Scenario%2+1,sg=(int)g.S.Key.Side;
  double bid=Px(b,sec,l.Scenario),quote=bid+(sg<0?b.Spread:0),exit=quote-sg*Slip(b.Asset,bid,cost);
  l.Exit=b.At.AddSeconds(sec);l.Closed=true;
  l.Return=(sg*(exit-l.Price)-l.EntryFee-Fee(b.Asset,exit,cost)-
    Funding(b.Asset,l.Price,cost,Math.Max(0,(l.Exit-l.Entry).TotalMinutes)))/l.PerRisk;
 }
 public List<ShadowResult> CompleteBar(DateTime now,MinuteBar b){
  Utc(now);Utc(b.At);Utc(b.AvailableUtc);
  if(now<clock||b.At.Ticks%TimeSpan.TicksPerMinute!=0||b.At.AddMinutes(1)>b.AvailableUtc||b.AvailableUtc>now||
     !Enum.IsDefined(b.Asset)||!new[]{b.O,b.H,b.L,b.C,b.Spread}.All(double.IsFinite)||
     b.L<=0||b.Spread<0||b.H<Math.Max(b.O,b.C)||b.L>Math.Min(b.O,b.C)||b.H<b.L)
    throw new ArgumentException("INVALID_OR_UNFINISHED_BAR");
  if(lastBar.TryGetValue(b.Asset,out var prev)){if(b.At<=prev)throw new ArgumentException("BAR_REWIND");if(b.At>prev.AddMinutes(1))gaps++;}
  clock=now;lastBar[b.Asset]=b.At;var output=new List<ShadowResult>();
  foreach(var g in active.Values.Where(x=>x.S.Key.Asset==b.Asset).ToArray()){
   if(g.S.At>b.At)continue;
   int sg=(int)g.S.Key.Side;
   if(g.Legs.Length==0){
    if(b.At!=g.S.At){active.Remove(g.S.Key);missing++;continue;}
    if(sg*(b.O-g.S.Anchor)<=0){active.Remove(g.S.Key);invalid++;continue;}
    g.Legs=new Leg[4];
    for(int i=0;i<4;i++){
     int cost=i%2+1;double slip=Slip(b.Asset,b.O,cost),entry0=b.O+(sg>0?b.Spread:0)+sg*slip;
     double anchor=g.S.Anchor+(sg<0?b.Spread:0),dist=Math.Max(MinDist(b.Asset),Math.Max(g.Spec.StopAtr*g.S.Atr,sg*(entry0-anchor)));
     double stop=entry0-sg*dist,target=entry0+sg*g.Spec.TargetR*dist;
     double planned=dist+Fee(b.Asset,entry0,cost)+Fee(b.Asset,target,cost)+slip+Funding(b.Asset,entry0,cost,g.Spec.HoldMinutes);
     double bid=Px(b,2,i),entry=bid+(sg>0?b.Spread:0)+sg*Slip(b.Asset,bid,cost),quote=bid+(sg<0?b.Spread:0);
     var deadline=b.At.AddMinutes(g.Spec.HoldMinutes);if(deadline>b.At.Date.AddHours(20))deadline=b.At.Date.AddHours(20);
     if(deadline<b.At.AddSeconds(2))deadline=b.At.AddSeconds(2);
     var l=new Leg{Scenario=i,Entry=b.At.AddSeconds(2),Deadline=deadline,Price=entry,Stop=stop,Target=target,PerRisk=planned,EntryFee=Fee(b.Asset,entry,cost)};g.Legs[i]=l;
     double actual=Math.Max(0,sg*(entry-stop))+Fee(b.Asset,entry,cost)+Fee(b.Asset,stop,cost)+Slip(b.Asset,bid,cost)+Funding(b.Asset,entry,cost,g.Spec.HoldMinutes);
     // Unit-risk reserve check is a proxy, not the actual account margin or minimum-lot check.
     if(sg*(target-quote)<=0||sg*(quote-stop)<=0||actual*(1-g.Spec.SizingReserve)>planned+1e-12){Close(g,l,b,2);protect++;}
    }
   }
   foreach(var l in g.Legs.Where(x=>!x.Closed)){
    int start=b.At==g.S.At?2:0;
    for(int sec=start;sec<60;sec++){
     double bid=Px(b,sec,l.Scenario),q=bid+(sg<0?b.Spread:0);
     if(b.At.AddSeconds(sec)>=l.Deadline||sg*(q-l.Stop)<=0||sg*(q-l.Target)>=0){Close(g,l,b,sec);break;}
    }
   }
   if(g.Legs.All(l=>l.Closed)){
    DateTime close=g.Legs.Max(l=>l.Exit);output.Add(new(g.S.Id,g.S.Key,g.S.Regime,g.S.At.AddSeconds(2),close,now,g.Legs.Select(x=>x.Return).ToArray()));
    cool[g.S.Key]=g.Legs.Max(l=>l.Exit.AddMinutes(l.Return<0?60:5));active.Remove(g.S.Key);completed++;
   }
  }
  return output;
 }
 public ShadowAudit Audit()=>new(submitted,completed,busy,invalid,active.Values.Count(g=>g.Legs.Length>0),active.Values.Count(g=>g.Legs.Length==0),missing,protect,gaps);
}
