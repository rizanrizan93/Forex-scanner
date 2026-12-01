using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Rizan.Research.V3;
static class Program {
 static void Main(string[] args){
   if(args.Length==1&&args[0]=="--selftest"){
     var d=new DateTime(2012,1,1,0,0,0,DateTimeKind.Utc);var g=new D1HandoffGate();
     bool denied=false;try{g.Observe(new(d,2,1),d);}catch(ArgumentException){denied=true;}
     if(!denied)throw new Exception("unfinished bar accepted");
     var marks=Enumerable.Range(0,850).Select(i=>new DailyGateBar(d.AddDays(i),100+i,99.9+i)).ToArray();
     HandoffDecision[] Build(IEnumerable<DailyGateBar> a){var k=new D1HandoffGate();return a.Select(x=>k.Observe(x,x.DayUtc.AddDays(1))).ToArray();}
     var all=Build(marks);
     if(all.Take(756).Any(x=>x.Allowed)||!all.Skip(756).Any(x=>x.Allowed))throw new Exception("warmup or breakout");
     foreach(int n in new[]{100,756,757,800,849})if(!all.Take(n).SequenceEqual(Build(marks.Take(n))))throw new Exception("prefix mismatch");
     Console.WriteLine("PASS causal D1_756 fixture: unfinished rejection, 756-day prior-high lookback, five prefixes");return;
   }
   if(args.Length!=3)throw new ArgumentException("daily.csv output.txt lookback");
   int look=int.Parse(args[2],CultureInfo.InvariantCulture);var gate=new D1HandoffGate(look);
   var data=new List<DailyGateBar>();
   foreach(var line in File.ReadLines(args[0]).Skip(1)){
     string[] a=line.Split(',');if(a.Length!=3)throw new Exception("daily CSV schema");
     var day=DateTime.ParseExact(a[0],"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal);
     data.Add(new(day,double.Parse(a[1],CultureInfo.InvariantCulture),double.Parse(a[2],CultureInfo.InvariantCulture)));
   }
   var rows=data.Select(x=>gate.Observe(x,x.DayUtc.AddDays(1))).ToArray();
   File.WriteAllText(args[1],string.Concat(rows.Where(x=>x.Allowed).Select(x=>x.AvailableUtc.ToString("yyyyMMdd",CultureInfo.InvariantCulture)+"\n")));
   foreach(int year in Enumerable.Range(2015,12)){
     var cut=new DateTime(year,1,1,0,0,0,DateTimeKind.Utc);var g=new D1HandoffGate(look);
     var prefix=data.Where(x=>x.DayUtc<cut).Select(x=>g.Observe(x,x.DayUtc.AddDays(1))).ToArray();
     if(!prefix.SequenceEqual(rows.Where(x=>x.AvailableUtc<=cut)))throw new Exception("PREFIX_FAIL "+year);
   }
   Console.WriteLine("D1_GATE count="+rows.Count(x=>x.Allowed)+" completed="+rows.Length+" 12 physical daily prefix tests passed");
 }
}
