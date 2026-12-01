using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.Research.Seed;
// Prospective research challenger. No historic admission code, no date-specific selection.
public sealed record SeedContract(int Sl,int Tp,int Hold,double StopAtr,double TargetR,int HoldMinutes);
public sealed record SeedQuote(DateTime At,double O,double H,double L,double C,double Spread);
public sealed record SeedDecision(DateTime At,int Family,int Symbol,int Side,int Matured,double Score,bool Admitted,int RiskIndex,int Sl,int Tp,int Hold,double Atr,double Anchor);
public sealed record SeedSettlement(DateTime Entry,DateTime Available,int Family,int Symbol,double R1,double R2);
public sealed class ProspectiveSeedSelector{
 public static SeedContract Contract(int id)=>id switch{
  10 or 11 or 14 or 16=>new(2,4,3,1.25,5,240),
  12=>new(2,3,3,1.25,4,240),
  13 or 15=>new(2,5,4,1.25,8,480),
  _=>throw new ArgumentException("unregistered family")
 };
 sealed class Leg{
  public double Entry,Distance,Stop,Target,Fee,Slip,SpreadCost;public int Cost;public double? R;
 }
 sealed class Trial{
  public SeedRaw Raw=null!;public SeedContract Contract=null!;public DateTime Deadline;public Leg[] Legs=null!;
 }
 readonly int window,min;readonly double threshold;
 readonly Dictionary<int,List<SeedSettlement>> history=new();
 readonly List<Trial> pending=new();
 DateTime last=DateTime.MinValue;public List<SeedSettlement> Settlements{get;}=new();
 public ProspectiveSeedSelector(int window=12,int min=6,double threshold=.025){
   if(min<2||window<min||!double.IsFinite(threshold)||threshold<0)throw new ArgumentException();
   this.window=window;this.min=min;this.threshold=threshold;
 }
 static Leg Make(SeedRaw r,SeedQuote q,SeedContract c,int cost){
   double slip=(r.Symbol==0?.00001:.05)*cost,fee=(r.Symbol==0?.00003:.03)*cost;
   // Base M1 is bid; stress uses a doubled spread and cost. No favorable ambiguity.
   double spread=q.Spread*cost,entry=q.O+(r.Side>0?spread:0)+r.Side*slip,anchor=r.Anchor+(r.Side<0?spread:0);
   double d=Math.Max(Math.Max(c.StopAtr*r.Atr,r.Side*(entry-anchor)),r.Symbol==0?.00005:.5);
   return new(){Entry=entry,Distance=d,Stop=entry-r.Side*d,Target=entry+r.Side*c.TargetR*d,Fee=fee,Slip=slip,Cost=cost,SpreadCost=spread};
 }
 public SeedDecision[] Advance(SeedQuote q,IReadOnlyList<SeedRaw> candidates){
   if(q.At.Kind!=DateTimeKind.Utc||q.At<=last||!double.IsFinite(q.O)||!double.IsFinite(q.H)||!double.IsFinite(q.L)||!double.IsFinite(q.C)||!double.IsFinite(q.Spread)||q.Spread<0||q.L<=0||q.H<Math.Max(q.O,q.C)||q.L>Math.Min(q.O,q.C))throw new ArgumentException("invalid quote");
   if(candidates.Any(x=>x.At!=q.At)||candidates.Select(x=>x.Id).Distinct().Count()!=candidates.Count)throw new ArgumentException("candidate timing/identity");
   var output=new List<SeedDecision>();
   foreach(var r in candidates.OrderBy(x=>x.Id)){
      var c=Contract(r.Id);if(!double.IsFinite(r.Atr)||r.Atr<=0||Math.Abs(r.Side)!=1||r.Side*(q.O-r.Anchor)<=0)throw new ArgumentException("invalid raw candidate");
      if(!history.TryGetValue(r.Id,out var h))history[r.Id]=h=new();
      // The strict timestamp guard excludes same-minute availability. Both cost arms must settle.
      var v=h.Where(x=>x.Available<q.At).OrderBy(x=>x.Available).ThenBy(x=>x.Entry).TakeLast(window).ToArray();
      double score=v.Sum(x=>Math.Min(x.R1,x.R2))/(v.Length+12d);
      bool admit=v.Length>=min&&score>=threshold;
      int risk=!admit?-1:score>=.40?3:score>=.225?2:score>=.075?1:0;
      output.Add(new(q.At,r.Id,r.Symbol,r.Side,v.Length,score,admit,risk,c.Sl,c.Tp,c.Hold,r.Atr,r.Anchor));
      pending.Add(new(){Raw=r,Contract=c,Deadline=new[]{q.At.AddMinutes(c.HoldMinutes),q.At.Date.AddHours(20)}.Min(),Legs=new[]{Make(r,q,c,1),Make(r,q,c,2)}});
   }
   // Current bar's OHLC is used only after its close, never by the decision above.
   for(int i=0;i<pending.Count;i++){
     var p=pending[i];int side=p.Raw.Side;
     foreach(var l in p.Legs){
        if(l.R.HasValue)continue;
        double spread=q.Spread*l.Cost,op=q.O+(side<0?spread:0),bad=(side>0?q.L:q.H+spread),good=(side>0?q.H:q.L+spread);double? fill=null;
        if(side*(op-l.Stop)<=0)fill=op-side*l.Slip;
        else if(side*(op-l.Target)>=0)fill=l.Target-side*l.Slip;
        else if(q.At>=p.Deadline)fill=op-side*l.Slip;
        else if(side*(bad-l.Stop)<=0)fill=l.Stop-side*l.Slip;
        else if(side*(good-l.Target)>=0)fill=l.Target-side*l.Slip;
        if(fill.HasValue){
           double rollover=p.Raw.Symbol==1?l.Entry*.00030*(q.At.Date-p.Raw.At.Date).TotalDays*l.Cost:0;
           l.R=(side*(fill.Value-l.Entry)-2*l.Fee-rollover)/(l.Distance+2*l.Fee+l.Slip);
        }
     }
     if(p.Legs.All(x=>x.R.HasValue)){
        var s=new SeedSettlement(p.Raw.At,q.At.AddMinutes(1),p.Raw.Id,p.Raw.Symbol,p.Legs[0].R!.Value,p.Legs[1].R!.Value);
        history[p.Raw.Id].Add(s);Settlements.Add(s);pending.RemoveAt(i--);
     }
   }
   last=q.At;return output.ToArray();
 }
}
