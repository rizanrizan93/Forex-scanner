using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Rizan.Research.V3;

// Opt-in audit only. No return value used by order entry, sizing, exits or broker.
static class V3NativeAudit {
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_V3_SHADOW_AUDIT")=="1";
 public sealed record MarketPoint(DateTime Available,double Trend,double Volatility,double Return);
 public sealed record EvidencePoint(string Arm,DateTime Entry,DateTime Closed,double Normal,double Stress);
 sealed record DayDecision(string Symbol,DateTime Day,string Regime,string? Proposed,string? ActiveShadow,int Matured,ArmScore[] Scores,string[] Decayed,bool ShadowAdmit);
 sealed record EquityMark(DateTime At,double Equity,double Peak,double ObservedDD,string HypotheticalState);
 static readonly List<DayDecision> decisions=new();
 static readonly List<EquityMark> marks=new();
 static string? folder;
 static double peak=100;
 static DateTime lastDay=DateTime.MinValue;
 static CrisisRecovery crisis=new();
 static long Day(DateTime at)=>at.Date.Ticks/TimeSpan.TicksPerDay;
 public static void Reset(string output){
  decisions.Clear();marks.Clear();folder=Path.GetDirectoryName(Path.GetFullPath(output));peak=100;lastDay=DateTime.MinValue;crisis=new();
 }
 // Inputs use prior closed D1 bars, and original M1 single-position paired shadow outcomes.
 // Arms are contract variants of the preserved tape, NOT independently generated strategy families.
 public static void Build(string symbol,IEnumerable<MarketPoint> market,IEnumerable<EvidencePoint> evidence,DateTime stop){
  if(!Enabled)return;
  var m=market.OrderBy(x=>x.Available).ToArray();
  var h=evidence.Where(x=>x.Closed>x.Entry&&double.IsFinite(x.Normal)&&double.IsFinite(x.Stress))
    .OrderBy(x=>x.Entry).ThenBy(x=>x.Arm,StringComparer.Ordinal)
    .Select(x=>(Id:symbol+":"+x.Arm+":"+x.Entry.Ticks.ToString("D19",System.Globalization.CultureInfo.InvariantCulture),Row:x)).ToArray();
  if(h.Select(x=>x.Id).Distinct(StringComparer.Ordinal).Count()!=h.Length)throw new Exception("duplicate V3 arm/entry");
  var arms=new[]{"BASE","TARGET_UP","STOP_DOWN"};
  if(h.Any(x=>!arms.Contains(x.Row.Arm)))throw new Exception("unknown V3 arm");
  var families=arms.ToDictionary(x=>x,x=>"INCUMBENT_CONTRACT");
  var book=new ShadowBook(arms);var online=new OnlineRegime();
  var edge=arms.ToDictionary(x=>x,x=>new EdgeDecay(.12));
  var gate=new ConfigurationGate("BASE",minimum:20,confirmations:3,cooldown:5);
  var labels=new Dictionary<DateTime,string>();
  // Market labels at availability D are trained only on features available at D.
  foreach(var q in m.Where(x=>x.Available.Date<=stop.Date)){
   double[] f={Math.Clamp(q.Trend,-10,10),Math.Clamp((q.Volatility+6)*2,-10,10),Math.Clamp(q.Return*100,-10,10)};
   if(f.Any(x=>!double.IsFinite(x)))continue;
   labels[q.Available.Date]=online.Observe(q.Available.Ticks,f).Regime;
  }
  var events=h.SelectMany(x=>new[]{(At:x.Row.Entry,Type:0,x.Id,x.Row),(At:x.Row.Closed,Type:1,x.Id,x.Row)})
    .OrderBy(x=>x.At).ThenBy(x=>x.Type).ThenBy(x=>x.Id,StringComparer.Ordinal).ToArray();
  int cursor=0,matured=0;
  string Label(DateTime t)=>labels.GetValueOrDefault(t.Date,"UNKNOWN");
  for(DateTime d=new(2012,1,1,0,0,0,DateTimeKind.Utc);d<=stop.Date;d=d.AddDays(1)){
   while(cursor<events.Length&&events[cursor].At<d){
    var e=events[cursor++];
    if(e.Type==0)book.Open(new(e.Id,e.Row.Arm,Label(e.Row.Entry),e.At.Ticks));
    else {
      // Paired 2x-cost shadows may have different exits; use worst of both R values.
      // This is conservative normalized shadow evidence, not actual paired financial execution.
      double stressed=Math.Min(e.Row.Normal,e.Row.Stress);
      book.Settle(e.Id,e.At.Ticks,e.At.Ticks,e.Row.Normal,stressed);
      edge[e.Row.Arm].Settle(e.At.Ticks,stressed);matured++;
    }
   }
   var regime=Label(d);var scores=Selector.Score(d.Ticks,regime,book.AsOf(d.Ticks),families);
   var eligible=scores.Where(x=>edge[x.Arm].State==EdgeState.Active).ToArray();
   // A shadow config can switch at a virtual boundary; this is NOT actual basket/ACK state.
   var g=gate.Evaluate(Day(d),eligible,true,true,matured);
   decisions.Add(new(symbol,d,regime,eligible.FirstOrDefault(x=>x.Score>0)?.Arm,g.Active,matured,scores,edge.Where(x=>x.Value.State!=EdgeState.Active).Select(x=>x.Key).ToArray(),g.Admit));
  }
 }
 public static void Observe(DateTime at,double equity){
  if(!Enabled)return;
  if(!double.IsFinite(equity)||equity<0)return;
  peak=Math.Max(peak,equity);
  crisis.MarkPeak(equity);
  if(at.Date<=lastDay)return;
  lastDay=at.Date;
  // Daily first-observation diagnostic uses all previously observed peaks; not an intraday risk gate.
  // No proof of independently recovered edge, fresh feed, or real flat state here.
  var risk=crisis.Observe(Day(at),equity,true,false,0,false,false,false);
  marks.Add(new(at,equity,peak,peak>0?1-equity/peak:1,risk.Mode.ToString()));
 }
 public static void Finish(){
  if(!Enabled)return;
  if(folder==null)throw new Exception("missing V3 audit folder");
  File.WriteAllText(Path.Combine(folder,"v3_shadow_decisions.json"),JsonSerializer.Serialize(decisions.OrderBy(x=>x.Day).ThenBy(x=>x.Symbol,StringComparer.Ordinal)));
  File.WriteAllText(Path.Combine(folder,"v3_equity_audit.json"),JsonSerializer.Serialize(marks));
 }
}
