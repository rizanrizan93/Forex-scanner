using System;
using System.Collections.Generic;
using System.IO;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using Rizan.Research.V3;
static class Program{
 static DateTime Parse(string s)=>DateTime.Parse(s,CultureInfo.InvariantCulture,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal);
 static double D(string s)=>double.Parse(s,CultureInfo.InvariantCulture);
 static List<ClosedBar>[] Aggregate(string path,DateTime start,DateTime cutoff,int[] widths){
   var lists=widths.Select(x=>new List<ClosedBar>()).ToArray();DateTime last=DateTime.MinValue;
   foreach(string line in File.ReadLines(path).Skip(1)){
     var p=line.Split(',');DateTime t=Parse(p[0]);if(t<start)continue;if(t>=cutoff)break;
     if(t<=last)throw new Exception("M1 order");last=t;double o=D(p[1]),h=D(p[2]),l=D(p[3]),c=D(p[4]);
     for(int j=0;j<widths.Length;j++){
       int n=widths[j];long ticks=TimeSpan.FromMinutes(n).Ticks;DateTime at=new(t.Ticks-t.Ticks%ticks,DateTimeKind.Utc);var a=lists[j];
       if(a.Count==0||a[^1].AtUtc!=at)a.Add(new(at,o,h,l,c,1,n));
       else{var b=a[^1];a[^1]=b with{High=Math.Max(h,b.High),Low=Math.Min(l,b.Low),Close=c,Count=b.Count+1};}
     }
   }
   foreach(var a in lists)if(a.Count>0&&a[^1].AvailableUtc>cutoff)a.RemoveAt(a.Count-1);
   return lists;
 }
 static ShadowAdmission[] RouteXau(string path,RawPhaseBSignal[] raw,DateTime start,DateTime cutoff){
   // D1 regime is seeded from the original full input, not just the post-2018 entry warmup.
   var d=Aggregate(path,Parse("2012-01-01T00:00:00Z"),cutoff,new[]{1440})[0];var rg=new OriginalD1Regime();
   var regimes=d.Select(x=>(At:x.AvailableUtc,R:rg.Observe(x,x.AvailableUtc))).ToArray();
   var groups=raw.GroupBy(x=>x.At).Select(x=>(At:x.Key,Rows:x.ToArray())).ToArray();
   var router=new OnlineShadowRouter();var results=new List<ShadowAdmission>();int i=0,j=0,r=0;
   int Regime(DateTime t){while(j<regimes.Length&&regimes[j].At<=t)r=regimes[j++].R;return r;}
   foreach(string line in File.ReadLines(path).Skip(1)){
     var a=line.Split(',');var t=Parse(a[0]);if(t<start)continue;if(t>=cutoff)break;
     while(i<groups.Length&&groups[i].At<t){var g=groups[i++];results.AddRange(router.DecideMissing(g.At,g.Rows,Regime(g.At)));}
     RawPhaseBSignal[] list=i<groups.Length&&groups[i].At==t?groups[i++].Rows:Array.Empty<RawPhaseBSignal>();
     var bar=new MinuteBar(t,D(a[1]),D(a[2]),D(a[3]),D(a[4]),D(a[5]));
     results.AddRange(router.Advance(bar,list,Regime(t)));
   }
   while(i<groups.Length&&groups[i].At<=cutoff){var g=groups[i++];results.AddRange(router.DecideMissing(g.At,g.Rows,Regime(g.At)));}
   return results.ToArray();
 }
 static void Main(string[] args){
   if(args.Length!=3)throw new ArgumentException("XAU.csv BTC.csv output.json");
   var start=Parse("2018-01-01T00:00:00Z");var first=Parse("2019-01-01T00:00:00Z");var end=Parse("2026-11-13T03:00:00Z");
   var xa=Aggregate(args[0],start,end,new[]{120,240,1440});var ba=Aggregate(args[1],first,end,new[]{240});
   var x=PhaseBRawSignals.Xau(xa[0],xa[1],xa[2],end,first);var b=PhaseBRawSignals.Btc(ba[0],end,first);
   var decisions=RouteXau(args[0],x,first,end);
   int prefixes=0,routerPrefixes=0;
   // Physical input truncation for these two cutoffs. No raw price redistribution.
   foreach(int year in new[]{2021,2024}){
     var cutoff=new DateTime(year,1,1,0,0,0,DateTimeKind.Utc);
     var xx=Aggregate(args[0],start,cutoff,new[]{120,240,1440});var bb=Aggregate(args[1],first,cutoff,new[]{240});
     var xp=PhaseBRawSignals.Xau(xx[0],xx[1],xx[2],cutoff,first);var bp=PhaseBRawSignals.Btc(bb[0],cutoff,first);
     if(!xp.SequenceEqual(x.Where(z=>z.At<=cutoff))||!bp.SequenceEqual(b.Where(z=>z.At<=cutoff)))throw new Exception("PHASEB_PREFIX "+year);
     prefixes+=2;
     var routed=RouteXau(args[0],xp.Where(z=>z.At<cutoff).ToArray(),first,cutoff);
     if(!routed.SequenceEqual(decisions.Where(z=>z.At<cutoff)))throw new Exception("XAU_ONLINE_ROUTER_PREFIX "+year);
     routerPrefixes++;
   }
   var counts=x.Concat(b).GroupBy(z=>z.Origin).ToDictionary(g=>g.Key,g=>g.Count());
   Console.WriteLine(JsonSerializer.Serialize(new{counts,prefixes,routerPrefixes,xauSelected=decisions.Count(z=>z.Selected)}));
   File.WriteAllText(args[2],JsonSerializer.Serialize(new{Classification="RAW_ENTRY_CANDIDATES_ONLY",Counts=counts,PhysicalPrefixes=prefixes,XauOnlineRouterPrefixes=routerPrefixes,XauOnlineRouterSelected=decisions.Count(z=>z.Selected),XauOnlineRouterDecisions=decisions,XAU=x,BTC=b}));
 }
}
