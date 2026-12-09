// CP136A market-state admission pilot. No archived outcome marks, fixed dates,
// strategy signal or execution modifications. Same shared wallet, reversible idle switching.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Rizan.Research.V3;
sealed class CaaeShadowSelector {
 record Mark(DateTime At,double Equity);
 readonly D1HandoffGate gate=new(756);
 readonly DailyGateBar[] bars;
 readonly DateTime start;
 readonly List<Mark> history=new();
 readonly List<object> changes=new();
 DateTime lastAt,lastApplied,growthStart;
 double lastEquity;
 bool actualGrowth,preferGrowth;
 bool? pending;
 int confirmations,index,days;
 public CaaeShadowSelector(string root,DateTime start){
  this.start=start;lastApplied=start;
  bars=File.ReadLines(Path.Combine(root,"market_daily.csv")).Select(line=>{
   var p=line.Split(',');if(p.Length!=3)throw new Exception("CAAE_DAILY_FORMAT");
   return new DailyGateBar(new DateTime(long.Parse(p[0],CultureInfo.InvariantCulture),DateTimeKind.Utc),
     double.Parse(p[1],CultureInfo.InvariantCulture),double.Parse(p[2],CultureInfo.InvariantCulture));
  }).ToArray();
  if(bars.Length==0)throw new Exception("CAAE_EMPTY_DAILY");
  for(int i=1;i<bars.Length;i++)if(bars[i].DayUtc<=bars[i-1].DayUtc)throw new Exception("CAAE_DAILY_ORDER");
 }
 Mark? Prior(DateTime at){
  int lo=0,hi=history.Count;
  while(lo<hi){int m=lo+(hi-lo)/2;if(history[m].At<at)lo=m+1;else hi=m;}
  return lo==0?null:history[lo-1];
 }
 public bool Advance(DateTime at,double equity,bool applied,double goal){
  if(at<lastAt||!double.IsFinite(equity))throw new Exception("CAAE_CLOCK_OR_EQUITY");
  if(lastAt!=default&&at.Date>lastAt.Date)history.Add(new(lastAt,lastEquity));
  if(applied!=actualGrowth){actualGrowth=applied;lastApplied=at;if(applied)growthStart=at;pending=null;confirmations=0;}
  while(index<bars.Length&&bars[index].DayUtc.AddDays(1)<=at){
   var b=bars[index++];var day=b.DayUtc.AddDays(1);
   var d=gate.Observe(b,day);
   if(day<start)continue;days++;
   bool want=actualGrowth;
   var cur=Prior(day);var a=Prior(day.AddDays(-365));var q=Prior(day.AddDays(-90));
   bool fresh=cur!=null&&cur.At>=day.AddDays(-7)&&cur.Equity>0;
   double? lg=null,sg=null;
   if(fresh&&a!=null&&q!=null&&a.Equity>0&&q.Equity>0&&a.At>=day.AddDays(-372)&&q.At>=day.AddDays(-97)&&a.At>=growthStart&&q.At>=growthStart){
    lg=Math.Log(cur!.Equity/a.Equity);sg=Math.Log(cur.Equity/q.Equity);
   }
   if(!actualGrowth){
    // Existing D1_756 regime admission and original wallet affordability threshold.
    if(d.Allowed&&fresh&&cur!.Equity>=goal)want=true;
   }else if(!d.Allowed&&lg.HasValue&&sg.HasValue&&lg.Value<=0&&sg.Value<=0&&day>lastApplied.AddDays(365))want=false;
   // Evidence arrives once per completed daily bar. No counting repeated events.
   if(want!=preferGrowth){
    if(pending==want)confirmations++;else{pending=want;confirmations=1;}
    if(confirmations>=4){preferGrowth=want;changes.Add(new{At=day,Growth=want,MarketAllowed=d.Allowed,PriorEquity=cur?.Equity,LongLog=lg,ShortLog=sg,LastEvidence=cur?.At});pending=null;confirmations=0;}
   }else{pending=null;confirmations=0;}
  }
  lastAt=at;lastEquity=equity;return preferGrowth;
 }
 public object Audit()=>new{Days=days,Changes=changes,PreferredGrowth=preferGrowth,CompletedBars=index,DailyWalletMarks=history.Count,ActualGrowth=actualGrowth,Policy="D1_756 plus paired negative 90/365-day actual-wallet returns, four completed observations; no inactive shadow"};
}
