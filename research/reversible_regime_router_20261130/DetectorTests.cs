using System;
using System.Collections.Generic;
using System.Linq;
using Rizan.Research;
static class DetectorTests {
 static void Check(bool ok,string label){if(!ok)throw new Exception(label);Console.WriteLine("PASS "+label);}
 static bool Reject(Action a){try{a();return false;}catch(ArgumentException){return true;}}
 static DateTime T(int i)=>new DateTime(2012,1,1,0,0,0,DateTimeKind.Utc).AddDays(i);
 static DailyBar Bar(int i,double c,double width=.002)=>new(T(i),T(i).AddMinutes(1),c,c*(1+width),c*(1-width),c);
 static Detection[] Build(int n,int direction){var d=new CausalDailyRegimeDetector(new());var a=new List<Detection>();for(int i=0;i<n;i++)a.Add(d.Observe(T(i).AddHours(1),Bar(i,100*Math.Exp(direction*.002*i))));return a.ToArray();}
 public static void Run(){
  var a=Build(500,1);var b=Build(350,1);Check(a.Take(350).SequenceEqual(b),"detector_prefix_invariant");
  Check(a[100].Market.Regime==MarketRegime.Unknown,"detector_warmup");
  Check(a[^1].Market.Regime==MarketRegime.Bull,"detector_bull");
  Check(Build(500,-1)[^1].Market.Regime==MarketRegime.Bear,"detector_bear");
  Check(Build(500,0)[^1].Market.Regime==MarketRegime.Range,"detector_range");
  var d=new CausalDailyRegimeDetector(new());for(int i=0;i<400;i++)d.Observe(T(i).AddHours(1),Bar(i,100));
  var x=d.Observe(T(400).AddHours(1),Bar(400,100,.2));Check(x.Market.Regime==MarketRegime.VolatilityShock,"detector_shock_overrides");
  Check(Reject(()=>d.Observe(T(400).AddHours(2),Bar(400,100))),"detector_duplicate_rejected");
  Check(Reject(()=>d.Observe(T(401),Bar(401,100))),"detector_future_rejected");
  Check(Reject(()=>d.Observe(T(402).AddHours(1),new(T(402),T(402).AddMinutes(1),100,99,98,100))),"detector_invalid_ohlc_rejected");
 }
}
