using System;
using System.Collections.Generic;
using System.Linq;

// Frozen CP12A M1 paired trial geometry. This is a virtual signal-level trial
// for CP103 evidence, NOT the actual native layered portfolio order simulator.
// Begin receives only the entry OPEN and spread; high/low arrive at minute close.
internal sealed class F3mSeedTrial {
 internal readonly record struct Bar(DateTime At,double Open,double High,double Low,double Spread);
 internal readonly record struct Result(DateTime Available,double Normal,double Stress);
 sealed class Leg {
  internal double Entry,Distance,Stop,Target,Fee,Slip;
  internal int Cost;
  internal double? R;
  internal DateTime Available;
 }
 readonly Leg[] legs;
 readonly int symbol,side;
 readonly DateTime entryAt,deadline;
 DateTime last;
 readonly double entryOpen,entrySpread;
 internal F3mSeedTrial(DateTime at,int symbol,int side,double atr,double anchor,double open,double spread,int sl,int tp,int hold){
  UtcMinute(at);
  if(symbol is <0 or >1||side is not (1 or -1)||!Positive(atr)||!Positive(anchor)||!Positive(open)||!double.IsFinite(spread)||spread<0||sl is <0 or >2||tp is <0 or >5||hold is <0 or >4)throw new ArgumentException("A5_TRIAL_GEOMETRY");
  this.symbol=symbol;this.side=side;entryAt=at;entryOpen=open;entrySpread=spread;
  double stopAtr=new[]{.35,.75,1.25}[sl],targetR=new[]{1.5,2,3,4,5,8}[tp];
  DateTime end=at.AddMinutes(new[]{30,60,120,240,480}[hold]);
  deadline=end<at.Date.AddHours(20)?end:at.Date.AddHours(20);
  legs=new[]{1,2}.Select(cost=>{
   var slip=(symbol==0?.00001:.05)*cost;
   var fee=(symbol==0?.00003:.03)*cost;
   double spr=spread*cost;
   double entry=open+(side>0?spr:0)+side*slip;
   double dist=Math.Max(Math.Max(stopAtr*atr,side*(entry-anchor-(side<0?spr:0))),symbol==0?.00005:.5);
   return new Leg{Entry=entry,Distance=dist,Stop=entry-side*dist,Target=entry+side*targetR*dist,Slip=slip,Fee=fee,Cost=cost};
  }).ToArray();
 }
 static bool Positive(double x)=>double.IsFinite(x)&&x>0;
 static void UtcMinute(DateTime t){if(t.Kind!=DateTimeKind.Utc||t.Ticks%TimeSpan.TicksPerMinute!=0)throw new ArgumentException("A5_UTC_MINUTE");}
 internal Result? Advance(Bar b,DateTime observed){
  UtcMinute(b.At);
  if(observed.Kind!=DateTimeKind.Utc||observed<b.At.AddMinutes(1)||b.At<entryAt||b.At<=last||legs.All(x=>x.R.HasValue)
   ||!Positive(b.Open)||!Positive(b.High)||!Positive(b.Low)||b.High<b.Open||b.Low>b.Open||!double.IsFinite(b.Spread)||b.Spread<0)
   throw new ArgumentException("A5_INVALID_OR_UNFINISHED_BAR");
  if(last==default&&(b.At!=entryAt||b.Open!=entryOpen||b.Spread!=entrySpread))throw new ArgumentException("A5_ENTRY_BAR_MISMATCH");
  last=b.At;
  foreach(var l in legs){
   if(l.R.HasValue)continue;
   double spr=b.Spread*l.Cost,op=b.Open+(side<0?spr:0);
   double bad=side>0?b.Low:b.High+spr,good=side>0?b.High:b.Low+spr;
   double fill;
   if(side*(op-l.Stop)<=0)fill=op-side*l.Slip;
   else if(side*(op-l.Target)>=0)fill=l.Target-side*l.Slip;
   else if(b.At>=deadline)fill=op-side*l.Slip;
   else if(side*(bad-l.Stop)<=0)fill=l.Stop-side*l.Slip;
   else if(side*(good-l.Target)>=0)fill=l.Target-side*l.Slip;
   else continue;
   double roll=symbol==1?l.Entry*.00030*(b.At.Date-entryAt.Date).Days*l.Cost:0;
   l.R=(side*(fill-l.Entry)-2*l.Fee-roll)/(l.Distance+2*l.Fee+l.Slip);
   l.Available=b.At.AddMinutes(1);
  }
  if(!legs.All(x=>x.R.HasValue))return null;
  return new(legs.Max(x=>x.Available),legs[0].R!.Value,legs[1].R!.Value);
 }
}

internal sealed class F3mSeedTrialBook {
 readonly F3mSeedRisk risk=new();
 readonly List<(long Id,F3mSeedTrial Trial)> pending=new();
 readonly int symbol;
 DateTime lastClosed,openAt;
 double open,spread;
 internal F3mSeedTrialBook(int symbol){if(symbol is <0 or >1)throw new ArgumentException(nameof(symbol));this.symbol=symbol;}
 internal void Open(DateTime at,double bid,double spr){
  if(at.Kind!=DateTimeKind.Utc||at.Ticks%TimeSpan.TicksPerMinute!=0||at<=lastClosed||openAt!=default||!double.IsFinite(bid)||bid<=0||!double.IsFinite(spr)||spr<0)throw new ArgumentException("A5_OPEN_CLOCK");
  openAt=at;open=bid;spread=spr;
 }
 internal F3mSeedRisk.Decision Candidate(int family,int originalRisk,int side,double atr,double anchor,int sl,int tp,int hold){
  if(openAt==default)throw new InvalidOperationException("A5_NO_OPEN");
  var trial=new F3mSeedTrial(openAt,symbol,side,atr,anchor,open,spread,sl,tp,hold);
  var d=risk.Decide(openAt,symbol,family,originalRisk);
  // CP103 collects evidence even when real admission is vetoed.
  pending.Add((d.Trial,trial));
  return d.Value;
 }
 internal int Close(F3mSeedTrial.Bar b,DateTime observed){
  if(openAt==default||b.At!=openAt||b.Open!=open||b.Spread!=spread||observed.Kind!=DateTimeKind.Utc||observed<b.At.AddMinutes(1)||!double.IsFinite(b.High)||!double.IsFinite(b.Low)||b.Low<=0||b.High<b.Open||b.Low>b.Open)throw new ArgumentException("A5_CLOSE_CLOCK");
  var settled=new List<(long Id,F3mSeedTrial.Result R)>();
  foreach(var t in pending){var r=t.Trial.Advance(b,observed);if(r.HasValue)settled.Add((t.Id,r.Value));}
  foreach(var t in settled.OrderBy(x=>x.R.Available).ThenBy(x=>x.Id))risk.Settle(t.Id,t.R.Available,t.R.Normal,t.R.Stress);
  var ids=settled.Select(x=>x.Id).ToHashSet();pending.RemoveAll(t=>ids.Contains(t.Id));
  lastClosed=b.At;openAt=default;return settled.Count;
 }
 internal int Pending=>pending.Count;
}
