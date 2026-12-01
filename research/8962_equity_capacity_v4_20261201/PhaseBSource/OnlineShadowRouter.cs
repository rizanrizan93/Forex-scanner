using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.Research.V3;
public sealed record MinuteBar(DateTime At,double Open,double High,double Low,double Close,double Spread);
public sealed record ShadowAdmission(DateTime At,string Origin,int Regime,int Matured,double Score,bool Eligible,bool Selected,string Reason);
// Equivalent to original ResearchShadowRouter for its added-family candidate stream.
// Unlike the offline research loop, it never evaluates an unsettled future bar.
public sealed class OnlineShadowRouter {
 sealed record Outcome(DateTime Closed,double R,int Regime,long Ordinal);
 sealed class Trade {
   public RawPhaseBSignal C=null!;public double Entry,Distance,Fee,Last;public int Regime;public long Ordinal;
 }
 readonly bool btc;readonly List<Trade> pending=new();readonly Dictionary<string,List<Outcome>> history=new(StringComparer.Ordinal);
 DateTime? lastBar;DateTime lastEvent=DateTime.MinValue;long ordinal;
 public OnlineShadowRouter(bool btc=false){this.btc=btc;}
 public ShadowAdmission[] DecideMissing(DateTime at,IReadOnlyList<RawPhaseBSignal> candidates,int regime){
    if(at<=lastEvent||candidates.Any(x=>x.At!=at))throw new ArgumentException("missing event chronology");
    lastEvent=at;
    return Decide(at,candidates,regime,null);
 }
 ShadowAdmission[] Decide(DateTime at,IReadOnlyList<RawPhaseBSignal> candidates,int regime,MinuteBar? first){
   var result=new List<ShadowAdmission>();var ordered=candidates.OrderBy(x=>x.Origin,StringComparer.Ordinal).ToArray();
   if(ordered.Select(x=>x.Origin).Distinct().Count()!=ordered.Length)throw new ArgumentException("duplicate origin at time");
   foreach(var c in ordered){
     if(c.At!=at||!double.IsFinite(c.Atr)||c.Atr<=0||c.Sl<=0||c.Tp<=0||c.Hold<=0||Math.Abs(c.Side)!=1)throw new ArgumentException("candidate");
     if(!history.TryGetValue(c.Origin,out var h))history[c.Origin]=h=new();
     var v=h.Where(y=>y.Closed<at).OrderBy(y=>y.Closed).ThenBy(y=>y.Ordinal).TakeLast(16).ToArray();
     int n=v.Length;double score=0;bool eligible=false;string reason;
     if(first==null)reason="MISSING_ENTRY_BAR";
     else if(regime==3)reason="VOLATILITY_STRESS";
     else if(n<5){eligible=true;reason="LOW_RISK_PROBATION";}
     else{
        double cnt=n,sum=0,sq=0;
        foreach(var y in v){double w=y.Regime==regime?1.5:1;cnt+=w-1;sum+=w*y.R;sq+=w*y.R*y.R;}
        double sd=Math.Sqrt(Math.Max(0,sq/cnt-Math.Pow(sum/cnt,2)));
        score=sum/(cnt+4)-.5*sd/Math.Sqrt(cnt);eligible=score>.025;reason=eligible?"POSITIVE_SHADOW_EDGE":"EDGE_BELOW_THRESHOLD";
     }
     result.Add(new(at,c.Origin,regime,n,score,eligible,false,reason));
     // Register every valid shadow candidate, even if rejected by the router.
     if(first!=null){
        double p=first.Open,d=c.Sl*c.Atr,fee=btc?.003*p:2*(Math.Max(first.Spread,.01)+.10);
        if(d>=2*fee)pending.Add(new Trade{C=c,Entry=p,Distance=d,Fee=fee,Regime=regime,Ordinal=ordinal++});
     }
   }
   var winner=result.Where(x=>x.Eligible).OrderByDescending(x=>x.Score).ThenBy(x=>x.Origin,StringComparer.Ordinal).FirstOrDefault();
   return result.Select(x=>x with{Selected=winner!=null&&x.Origin==winner.Origin}).ToArray();
 }
 // In a live adapter, call Admit at bar open and Settle only after that minute closes.
 // The replay convenience method below calls both in chronological order.
 MinuteBar? current;
 public ShadowAdmission[] Admit(MinuteBar first,IReadOnlyList<RawPhaseBSignal> candidates,int regime){
    if(current!=null||first.At<=lastEvent||first.At.Kind!=DateTimeKind.Utc||!double.IsFinite(first.Open)||first.Open<=0||!double.IsFinite(first.Spread)||first.Spread<0)throw new ArgumentException("open chronology/quote");
    current=first;lastEvent=first.At;
    return Decide(first.At,candidates,regime,first);
 }
 public void Settle(MinuteBar closed,DateTime availableUtc){
    if(current==null||current.At!=closed.At||current.Open!=closed.Open||current.Spread!=closed.Spread||availableUtc<closed.At.AddMinutes(1)||
       !double.IsFinite(closed.High)||!double.IsFinite(closed.Low)||!double.IsFinite(closed.Close)||closed.High<Math.Max(closed.Open,closed.Close)||closed.Low>Math.Min(closed.Open,closed.Close))throw new ArgumentException("unfinished or different M1");
    for(int i=0;i<pending.Count;i++){
       var p=pending[i];var x=p.C;double v=x.Side*(closed.Open-p.Entry),d=p.Distance;double? ret=null;
       if(btc&&(closed.At.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||closed.At.DayOfWeek==DayOfWeek.Friday&&closed.At.Hour>=22))ret=p.Last;
       else if(v<=-d)ret=v;else if(v>=d*x.Tp)ret=d*x.Tp;else if(closed.At-x.At>=TimeSpan.FromMinutes(x.Hold))ret=v;
       else if(btc&&closed.At>x.At&&lastBar.HasValue&&closed.At-lastBar.Value>TimeSpan.FromMinutes(1))ret=v;
       else{
          double bad=x.Side*((x.Side==1?closed.Low:closed.High)-p.Entry),good=x.Side*((x.Side==1?closed.High:closed.Low)-p.Entry);
          if(bad<=-d)ret=-d;else if(good>=d*x.Tp)ret=d*x.Tp;
       }
       if(ret.HasValue){
          double financing=btc?0:p.Entry*.00030*(closed.At.Date-x.At.Date).TotalDays;
          history[x.Origin].Add(new(availableUtc,(ret.Value-p.Fee-financing)/(d+p.Fee),p.Regime,p.Ordinal));pending.RemoveAt(i--);
       }else p.Last=x.Side*(closed.Close-p.Entry);
    }
    lastBar=closed.At;current=null;
 }
 public ShadowAdmission[] Advance(MinuteBar row,IReadOnlyList<RawPhaseBSignal> candidates,int regime){
    var decisions=Admit(row,candidates,regime);Settle(row,row.At.AddMinutes(1));return decisions;
 }
}
public sealed class OriginalD1Regime {
 readonly Queue<double> vol=new();double fast,slow,atr,previous;int count;DateTime? last;
 public int Observe(ClosedBar d,DateTime availableUtc){
   if(d.Minutes!=1440||availableUtc<d.AvailableUtc||(last.HasValue&&d.AtUtc<=last.Value)||d.Close<=0)throw new ArgumentException("daily regime");
   double pc=count==0?d.Close:previous;
   double tr=Math.Max(d.High-d.Low,Math.Max(Math.Abs(d.High-pc),Math.Abs(d.Low-pc)));
   atr=count==0?tr:atr+(tr-atr)*2/15;fast=count==0?d.Close:fast+(d.Close-fast)*2/21;slow=count==0?d.Close:slow+(d.Close-slow)*2/81;
   double v=atr/d.Close;var past=vol.OrderBy(x=>x).ToArray();bool stress=past.Length>=60&&v>past[(int)Math.Floor(.85*(past.Length-1))];
   vol.Enqueue(v);if(vol.Count>120)vol.Dequeue();
   int r=count<79?0:stress?3:fast-slow>.5*atr?1:slow-fast>.5*atr?-1:0;
   count++;previous=d.Close;last=d.AtUtc;return r;
 }
}
