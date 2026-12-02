using System;
using System.Linq;
using System.Collections.Generic;
using System.Text.Json;
using System.IO;
using Rizan.Portfolio;
using X=Rizan.Portfolio.Xau;
using E=Rizan.Portfolio.Eur;

// Opt-in isolated native SELL specialist: same incumbent execution, only
// admission changed. Never use the realized V4 ledger to decide admissions.
// Each decision uses completed UTC daily observations only.
static class NativeBearAdmission {
 public static string Mode=>Environment.GetEnvironmentVariable("RESEARCH_NATIVE_BEAR")??"off";
 public static bool Enabled=>Mode!="off";
 // Independent portfolio-size diagnostic only. No deposits or balance resets.
 public static double Initial {
  get {
   string v=Environment.GetEnvironmentVariable("RESEARCH_BEAR_INITIAL")??"100";
   if(v=="100")return 100;
   if(!Enabled)throw new Exception("NONDEFAULT_INITIAL_REQUIRES_BEAR_RESEARCH");
   return v switch{"5000"=>5000,"100000"=>100000,_=>throw new Exception("INVALID_BEAR_INITIAL")};
  }
 }
 public static string Assets=>Environment.GetEnvironmentVariable("RESEARCH_BEAR_ASSETS")??"ALL";
 static bool Asset(string symbol)=>Assets=="ALL"||Assets=="XB"&&symbol!="EURUSD";

 public sealed record Daily(DateTime DayUtc,double High,double Close,int Count);
 public sealed record Decision(DateTime AvailableUtc,bool Early,bool Persistent,bool Drawdown);
 public static List<Daily> Aggregate(IEnumerable<Row> rows){
  var result=new List<Daily>();foreach(var r in rows){
   if(result.Count==0||result[^1].DayUtc!=r.At.Date)result.Add(new(r.At.Date,r.High,r.Close,1));
   else {var p=result[^1];result[^1]=p with{High=Math.Max(p.High,r.High),Close=r.Close,Count=p.Count+1};}
  }return result.Where(x=>x.Count>=600).ToList();
 }
 public static List<Decision> Build(IEnumerable<Daily> daily){
  var d=daily.Where(x=>x.Count>=600).ToArray();
  var close=new List<double>();var high=new List<double>();var slow100=new List<double>();var slow200=new List<double>();
  var returns=new List<double>();var early=new List<bool>();var strict=new List<bool>();var stress=new List<bool>();
  var result=new List<Decision>();
  double e20=0,e30=0,e60=0,e100=0,e200=0;
  double Step(double prev,double x,int n,int i)=>i==0?x:prev+(x-prev)*2d/(n+1);
  for(int i=0;i<d.Length;i++){
   var b=d[i];if(b.Close<=0||b.High<b.Close||(i>0&&b.DayUtc<=d[i-1].DayUtc))throw new Exception("INVALID_BEAR_DAILY");
   e20=Step(e20,b.Close,20,i);e30=Step(e30,b.Close,30,i);e60=Step(e60,b.Close,60,i);e100=Step(e100,b.Close,100,i);e200=Step(e200,b.Close,200,i);
   bool a=i>=229&&e30<e100&&b.Close<e100&&e100<slow100[i-20];
   bool s=i>=229&&e60<e200&&b.Close<e200&&e200<slow200[i-30];
   if(i>0)returns.Add(b.Close/close[^1]-1);
   double sd=0;if(returns.Count>=20){var r=returns.TakeLast(20).ToArray();var m=r.Average();sd=Math.Sqrt(r.Sum(x=>(x-m)*(x-m))/19);}
   bool v=i>=80&&e20<e60&&b.Close<e60&&b.Close/high.TakeLast(60).Max()-1 < -3*sd;
   early.Add(a);strict.Add(s);stress.Add(v);
   result.Add(new(b.DayUtc.AddDays(1),a&&early.Count>=30&&early.TakeLast(30).Count(x=>x)>=20,s&&strict.Count>=30&&strict.TakeLast(30).Count(x=>x)>=20,v&&stress.Count>=20&&stress.TakeLast(20).Count(x=>x)>=12));
   close.Add(b.Close);high.Add(b.High);slow100.Add(e100);slow200.Add(e200);
  }return result;
 }
 public static bool Allowed(List<Decision> d,DateTime at){
  if(Mode=="sell")return true;
  int lo=0,hi=d.Count;while(lo<hi){int m=(lo+hi)/2;if(d[m].AvailableUtc<=at)lo=m+1;else hi=m;}
  if(lo==0||at-d[lo-1].AvailableUtc>TimeSpan.FromDays(4))return false;
  var v=d[lo-1];return Mode switch{"early"=>v.Early,"persistent"=>v.Persistent,"drawdown"=>v.Drawdown,_=>throw new Exception("INVALID_NATIVE_BEAR_MODE")};
 }
 public static (Tape Xau,Tape Eur,Dictionary<DateTime,BtcSignal> Btc) Filter(Data xd,Data ed,Data bd,Tape xt,Tape et,Dictionary<DateTime,BtcSignal> bt,string output){
  if(!Enabled)return(xt,et,bt);
  if(Assets!="ALL"&&Assets!="XB")throw new Exception("INVALID_BEAR_ASSETS");
  if(Mode!="sell"&&Mode!="early"&&Mode!="persistent"&&Mode!="drawdown")throw new Exception("INVALID_NATIVE_BEAR_MODE");
  var x=Build(Aggregate(xd.Rows));var e=Build(Aggregate(ed.Rows));var b=Build(Aggregate(bd.Rows));
  var nx=xt.Signals.Where(p=>Asset("XAUUSD")&&((X.Signal)p.Value.Signal).Side<0&&Allowed(x,p.Key)).ToDictionary(p=>p.Key,p=>p.Value);
  var ne=et.Signals.Where(p=>Asset("EURUSD")&&((E.Signal)p.Value.Signal).Side<0&&Allowed(e,p.Key)).ToDictionary(p=>p.Key,p=>p.Value);
  var nb=bt.Where(p=>Asset("BTCUSD")&&p.Value.Side<0&&Allowed(b,p.Key)).ToDictionary(p=>p.Key,p=>p.Value);
  File.WriteAllText(output+".bear_gate.json",JsonSerializer.Serialize(new{Mode,Initial,Assets,XauDays=x,EurDays=e,BtcDays=b,XauSignals=nx.Keys.OrderBy(k=>k),EurSignals=ne.Keys.OrderBy(k=>k),BtcSignals=nb.Keys.OrderBy(k=>k),InputSignals=new{Xau=xt.Signals.Count,Eur=et.Signals.Count,Btc=bt.Count},OutputSignals=new{Xau=nx.Count,Eur=ne.Count,Btc=nb.Count}}));
  Console.WriteLine($"BEAR_NATIVE_GATE {Mode} XAU={nx.Count} EUR={ne.Count} BTC={nb.Count}");
  return(new Tape(nx,xt.Confirmations),new Tape(ne,et.Confirmations),nb);
 }
 public static void SelfTest(){
  var start=new DateTime(2010,1,1,0,0,0,DateTimeKind.Utc);
  var ds=Enumerable.Range(0,500).Select(i=>new Daily(start.AddDays(i),1000-i+1,1000-i,1440)).ToArray();
  var full=Build(ds);var prefix=Build(ds.Take(350));if(!full.Take(350).SequenceEqual(prefix)||!prefix[^1].Persistent||prefix[^1].AvailableUtc!=ds[349].DayUtc.AddDays(1))throw new Exception("BEAR_D1_PREFIX");
  var altered=ds.Take(350).Concat(ds.Skip(350).Select(p=>p with{High=p.High*2,Close=p.Close*2}));if(!Build(altered).Take(350).SequenceEqual(prefix))throw new Exception("BEAR_D1_FUTURE_READ");
  var recovery=ds.Take(350).Append(new Daily(ds[350].DayUtc,5000,4900,1440));if(Build(recovery)[^1].Persistent)throw new Exception("BEAR_CURRENT_REGIME_INVALIDATION");
  if(Mode=="persistent"&&(Allowed(prefix,ds[0].DayUtc)||!Allowed(prefix,ds[349].DayUtc.AddDays(1))||Allowed(prefix,ds[349].DayUtc.AddDays(6))))throw new Exception("BEAR_FRESHNESS");
  Console.WriteLine("PASS native bear completed-day prefix, changed-future invariance, stale/missing gate rejection");
 }
}
