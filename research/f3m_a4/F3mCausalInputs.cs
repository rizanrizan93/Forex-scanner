using System;
using System.Collections.Generic;
using System.Linq;
using Rizan.Research.V3;

// Only completed UTC M1 inputs, certified upstream. Never create synthetic gap bars.
// This is an input adapter, not a broker feed or a verified market_daily.csv reconstruction.
internal sealed class F3mDailyFeed {
 readonly List<DailyGateBar> rows=new();
 DateTime day,lastMinute;
 double high,close;
 bool active;
 internal IReadOnlyList<DailyGateBar> Bars=>rows;
 internal DateTime Watermark{get;private set;}
 internal F3mDailyFeed(DateTime start){
  RequireUtc(start);
  if(start.TimeOfDay!=TimeSpan.Zero)throw new ArgumentException("A4_START_NOT_UTC_DAY");
  Watermark=start;
 }
 static void RequireUtc(DateTime t){if(t.Kind!=DateTimeKind.Utc)throw new ArgumentException("A4_UTC_REQUIRED");}
 void Seal(DateTime at){
  if(active&&day.AddDays(1)<=at){rows.Add(new DailyGateBar(day,high,close));active=false;}
 }
 internal void Advance(DateTime certifiedThrough){
  RequireUtc(certifiedThrough);
  if(certifiedThrough<Watermark)throw new InvalidOperationException("A4_WATERMARK_REGRESSION");
  Seal(certifiedThrough);Watermark=certifiedThrough;
 }
 internal void Ingest(DateTime minute,double h,double c,DateTime certifiedThrough){
  RequireUtc(minute);RequireUtc(certifiedThrough);
  var available=minute.AddMinutes(1);
  if(minute.Ticks%TimeSpan.TicksPerMinute!=0||minute<Watermark||minute<=lastMinute||certifiedThrough<available||
     !double.IsFinite(h)||!double.IsFinite(c)||c<=0||h<c)throw new ArgumentException("A4_INVALID_OR_LATE_M1");
  Seal(minute);
  if(!active){day=minute.Date;high=h;active=true;}else high=Math.Max(high,h);
  close=c;lastMinute=minute;
  Advance(certifiedThrough);
 }
}

// Port of CP103/CP117 risk selection and mature negative-edge veto, not raw entry generator.
// Source: cp117_frozen/cp103_bootstrap.py; the caller must supply independent settled
// paired trials using the frozen CP12A fill geometry and certified chronology.
internal sealed class F3mSeedRisk {
 internal readonly record struct Decision(int EncodedId,int Risk,bool Keep,int Matured);
 internal readonly record struct Key(int Symbol,int Family);
 sealed record Pair(Key Key,DateTime Available,long Sequence,double N,double S);
 readonly Dictionary<Key,Queue<(double N,double S)>> history=new();
 readonly PriorityQueue<Pair,(long,long)> pending=new();
 readonly Dictionary<long,(Key Key,DateTime At)> trials=new();
 readonly HashSet<long> settled=new();
 static readonly double[] Risks={.02,.03,.04,.05};
 DateTime last;
 long sequence;
 static void Utc(DateTime t){if(t.Kind!=DateTimeKind.Utc)throw new ArgumentException("A4_UTC_REQUIRED");}
 internal (long Trial,Decision Value) Decide(DateTime at,int symbol,int family,int originalRisk){
  Utc(at);
  if(at<last||symbol is <0 or >1||family<=0||originalRisk is <0 or >3)throw new ArgumentException("A4_INVALID_SEED_DECISION");
  last=at;
  while(pending.TryPeek(out var p,out var priority)&&priority.Item1<at.Ticks){
   pending.Dequeue();
   if(!history.TryGetValue(p.Key,out var q))history.Add(p.Key,q=new());
   q.Enqueue((p.N,p.S));if(q.Count>32)q.Dequeue();
  }
  var k=new Key(symbol,family);
  var v=history.GetValueOrDefault(k)?.ToArray()??Array.Empty<(double N,double S)>();
  int risk=originalRisk;bool keep=true;
  if(v.Length>=16){
   double best=double.NegativeInfinity;risk=0;
   for(int r=0;r<=originalRisk;r++){
    var w=v.Select(x=>(N:1+Risks[r]*x.N,S:1+Risks[r]*x.S)).ToArray();
    double score=w.Any(x=>x.N<=0||x.S<=0)?double.NegativeInfinity:Math.Min(w.Average(x=>Math.Log(x.N)),w.Average(x=>Math.Log(x.S)));
    if(score>best){best=score;risk=r;}
   }
  }
  if(v.Length==32&&risk==0&&v.All(x=>1+Risks[0]*x.N>0&&1+Risks[0]*x.S>0)){
   var n=v.Select(x=>Math.Log(1+Risks[0]*x.N)).ToArray();
   var s=v.Select(x=>Math.Log(1+Risks[0]*x.S)).ToArray();
   double m=s.Average(),sd=Math.Sqrt(s.Sum(x=>(x-m)*(x-m))/(s.Length-1));
   if(m+2*sd/Math.Sqrt(s.Length)<0&&n.Average()<=0)keep=false;
  }
  var id=++sequence;trials.Add(id,(k,at));
  return(id,new(1000+10*family+risk,risk,keep,v.Length));
 }
 internal void Settle(long trial,DateTime available,double normal,double stress){
  Utc(available);
  if(!trials.TryGetValue(trial,out var t)||available<=t.At||available<last||!double.IsFinite(normal)||!double.IsFinite(stress)||!settled.Add(trial))
   throw new InvalidOperationException("A4_INVALID_DUPLICATE_OR_LATE_SETTLEMENT");
  pending.Enqueue(new(t.Key,available,trial,normal,stress),(available.Ticks,trial));
 }
}
