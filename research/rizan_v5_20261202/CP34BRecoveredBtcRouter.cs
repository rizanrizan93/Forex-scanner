using System;
using System.Globalization;
using System.Collections.Generic;
using System.Linq;
using System.IO;
namespace Rizan.CP34B;
// Isolated signal source recovery only: no broker, portfolio, or realized PnL input.
public static class RecoveredBtcRouter {
 public readonly record struct Bar(DateTime At,double Open,double High,double Low,double Close);
 public readonly record struct Signal(DateTime AvailableUtc,string Origin,int Side,double StopDistance,double TargetR,int HoldingHours);
 sealed record Feature(double Atr,double Ema20,double Ema80,double Rsi,double Er20);
 static double Ewm(double prior,double current,double alpha)=>double.IsNaN(prior)?current:(1-alpha)*prior+alpha*current;
 static Feature Update(List<Bar> b,List<Feature> features,ref double gain,ref double loss) {
  int i=b.Count-1;var x=b[i];double tr=i==0?x.High-x.Low:Math.Max(x.High-x.Low,Math.Max(Math.Abs(x.High-b[i-1].Close),Math.Abs(x.Low-b[i-1].Close)));
  double atr=Ewm(i==0?double.NaN:features[^1].Atr,tr,1d/14);
  double e20=Ewm(i==0?double.NaN:features[^1].Ema20,x.Close,2d/21),e80=Ewm(i==0?double.NaN:features[^1].Ema80,x.Close,2d/81);
  if(i>0){double diff=x.Close-b[i-1].Close;gain=Ewm(gain,Math.Max(diff,0),1d/14);loss=Ewm(loss,Math.Max(-diff,0),1d/14);}
  double rsi=100-100/(1+gain/Math.Max(loss,1e-8));double er=double.NaN;
  if(i>=20){double sum=0;for(int k=i-19;k<=i;k++)sum+=Math.Abs(b[k].Close-b[k-1].Close);er=Math.Abs(x.Close-b[i-20].Close)/Math.Max(sum,1e-8);}
  return new(atr,e20,e80,rsi,er);
 }
 static (double high,double low) Prior(List<Bar> b,int count){
  int i=b.Count-1;if(i<count)return(double.NaN,double.NaN);
  double hi=double.NegativeInfinity,lo=double.PositiveInfinity;
  for(int k=i-count;k<i;k++){hi=Math.Max(hi,b[k].High);lo=Math.Min(lo,b[k].Low);}return(hi,lo);
 }
 static bool Valid(Bar b)=>b.At.Kind==DateTimeKind.Utc&&b.At.Minute==0&&b.At.Second==0&&b.At.Millisecond==0&&
  double.IsFinite(b.Open)&&double.IsFinite(b.High)&&double.IsFinite(b.Low)&&double.IsFinite(b.Close)&&b.Low>0&&b.High>=Math.Max(b.Open,b.Close)&&b.Low<=Math.Min(b.Open,b.Close);
 public static List<Signal> Build(IEnumerable<Bar> source){
  var h1=new List<Bar>();var h4=new List<Bar>();var f1=new List<Feature>();var f4=new List<Feature>();var result=new List<Signal>();
  double g1=double.NaN,l1=double.NaN,g4=double.NaN,l4=double.NaN;
  foreach(var x in source){
   if(!Valid(x)||(h1.Count==0&&x.At.Hour%4!=0)||(h1.Count>0&&x.At!=h1[^1].At.AddHours(1)))throw new ArgumentException("INVALID_OR_NONCONTIGUOUS_H1");
   h1.Add(x);var a=Update(h1,f1,ref g1,ref l1);f1.Add(a);var at=x.At.AddHours(1);
   bool complete=at.Hour%4==0;
   if(complete){
    if(h1.Count<4)throw new ArgumentException("INCOMPLETE_FIRST_H4");
    var z=h1.GetRange(h1.Count-4,4);
    h4.Add(new Bar(z[0].At,z[0].Open,z.Max(q=>q.High),z.Min(q=>q.Low),z[^1].Close));f4.Add(Update(h4,f4,ref g4,ref l4));
   }
   int i=h1.Count-1;if(i<=410||f4.Count==0)continue;var h=h4[^1];var f=f4[^1];var (h4hi,h4lo)=Prior(h4,20);var (h1hi,h1lo)=Prior(h1,24);
   if(!double.IsFinite(f.Atr))continue;
   int side=0;string origin="";double dist=0;int hold=0;
   // Original regime gate excludes sweep in highly efficient trend, and EMA in low efficiency.
   if(complete&&!(f.Er20>=.5)){
    bool buy=h.Low<h4lo-.05*f.Atr&&h.Close>h4lo+.05*f.Atr&&h.Close>h.Open&&f.Rsi<70;
    bool sell=h.High>h4hi+.05*f.Atr&&h.Close<h4hi-.05*f.Atr&&h.Close<h.Open&&f.Rsi>30;
    if(buy||sell){side=sell?-1:1;origin="SWEEP20";dist=f.Atr*1.5;hold=72;}
   }
   if(side==0&&f.Er20>.15&&!(f.Er20<.2)){
    bool buy=f.Ema20>f.Ema80&&h.Close>f.Ema80&&x.Low<=f.Ema20&&x.Close>f.Ema20&&x.Close>x.Open&&x.Close>a.Ema20&&x.Close-x.Open>.25*a.Atr;
    bool sell=f.Ema20<f.Ema80&&h.Close<f.Ema80&&x.High>=f.Ema20&&x.Close<f.Ema20&&x.Close<x.Open&&x.Close<a.Ema20&&x.Open-x.Close>.25*a.Atr;
    if(buy||sell){side=sell?-1:1;origin="EMA20";dist=a.Atr*2;hold=128;}
   }
   if(side==0&&h1hi-h1lo<1.5*f.Atr){
    bool buy=x.Close>h1hi+.02*f.Atr&&f.Ema20>f.Ema80&&x.Close>x.Open;
    bool sell=x.Close<h1lo-.02*f.Atr&&f.Ema20<f.Ema80&&x.Close<x.Open;
    if(buy||sell){side=sell?-1:1;origin="COMPRESS24";dist=a.Atr*1.5;hold=72;}
   }
   if(side!=0){if(!double.IsFinite(dist)||dist<=0)throw new Exception("INVALID_STOP_DISTANCE");result.Add(new(at,origin,side,dist,10,hold));}
  }
  return result;
 }
 static IEnumerable<Bar> Read(string path){
  using var r=new StreamReader(path);if(r.ReadLine()!="timestamp,open,high,low,close")throw new ArgumentException("H1_SCHEMA");
  string? line;var c=CultureInfo.InvariantCulture;
  while((line=r.ReadLine())!=null){var v=line.Split(',');if(v.Length!=5)throw new ArgumentException("H1_ROW");
   yield return new(DateTime.Parse(v[0],c,DateTimeStyles.AdjustToUniversal|DateTimeStyles.AssumeUniversal),double.Parse(v[1],c),double.Parse(v[2],c),double.Parse(v[3],c),double.Parse(v[4],c));}
 }
 static void SelfTest(){
  var t=new DateTime(2019,1,1,0,0,0,DateTimeKind.Utc);var rand=new Random(34122026);double prev=3000;var b=new List<Bar>();
  for(int i=0;i<4000;i++){double open=prev,close=open*(1+(rand.NextDouble()-.48)*.025);b.Add(new(t.AddHours(i),open,Math.Max(open,close)*(1+rand.NextDouble()*.005),Math.Min(open,close)*(1-rand.NextDouble()*.005),close));prev=close;}
  var all=Build(b);var p=Build(b.Take(2500));if(all.Count==0||!all.Where(s=>s.AvailableUtc<=t.AddHours(2500)).SequenceEqual(p))throw new Exception("PREFIX_FAILED");
  var altered=b.Take(2500).Concat(b.Skip(2500).Select(x=>new Bar(x.At,x.Open*2,x.High*2,x.Low*2,x.Close*2)));if(!Build(altered).Where(s=>s.AvailableUtc<=t.AddHours(2500)).SequenceEqual(p))throw new Exception("FUTURE_FAILED");
  try{Build(b.Take(100).Concat(b.Skip(101)));throw new InvalidOperationException("GAP_NOT_REJECTED");}catch(ArgumentException){}
  Console.WriteLine($"PASS CP34B synthetic prefix and altered-future checks, full_signals={all.Count}, prefix_signals={p.Count}");
 }
 public static int Main(string[] args){
  if(args.Length==1&&args[0]=="--selftest"){SelfTest();return 0;}
  if(args.Length!=2)throw new ArgumentException("usage input_H1.csv output_signals.csv");
  var signals=Build(Read(args[0]));using var w=new StreamWriter(args[1]);w.WriteLine("available_utc,origin,side,stop_distance,target_R,holding_hours");
  foreach(var x in signals)w.WriteLine(FormattableString.Invariant($"{x.AvailableUtc:yyyy-MM-ddTHH:mm:ssZ},{x.Origin},{x.Side},{x.StopDistance:R},{x.TargetR:R},{x.HoldingHours}"));
  Console.WriteLine($"CP34B_SIGNALS {signals.Count}");return 0;
 }
}
