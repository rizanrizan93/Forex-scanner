using System;
using System.Linq;
using System.Collections.Generic;
using Rizan.Shadow;
static class Tests {
 static DateTime T(int m)=>new DateTime(2012,1,2,8,0,0,DateTimeKind.Utc).AddMinutes(m);
 static void Check(bool ok,string label){if(!ok)throw new Exception(label);Console.WriteLine("PASS "+label);}
 static bool Reject(Action a){try{a();return false;}catch(ArgumentException){return true;}}
 static ModuleKey buy=new("BUY",Asset.Xau,Side.Buy),sell=new("SELL",Asset.Xau,Side.Sell);
 static ModuleSpec[] Specs()=>new[]{new ModuleSpec(buy,1,2,3,.15,true),new ModuleSpec(sell,1,2,3,.15)};
 static MinuteBar Bar(int i,double o,double h,double l,double c)=>new(Asset.Xau,T(i),T(i+1),o,h,l,c,.02);
 static Signal S(ModuleKey k,int i,string id,Regime r)=>new(id,k,T(i),T(i),r,1,k.Side==Side.Buy?99:101);
 static List<ShadowResult> Run(int n){
  var b=new ShadowBook(Specs());var r=new List<ShadowResult>();
  b.Submit(T(0),S(buy,0,"b",Regime.Bull));b.Submit(T(0),S(sell,0,"s",Regime.Bull));
  for(int i=0;i<n;i++)r.AddRange(b.CompleteBar(T(i+1),i==0?Bar(i,100,100.2,99.9,100.1):Bar(i,100.1,103,100,102)));
  return r;
 }
 public static void Main(){
  var b=new ShadowBook(Specs());Check(b.Submit(T(0),S(buy,0,"b",Regime.Bull)),"submit_active_module");
  Check(b.Submit(T(0),S(sell,0,"s",Regime.Bull)),"submit_inactive_module");
  Check(Reject(()=>b.CompleteBar(T(0),Bar(0,100,101,99,100))),"unfinished_bar_rejected");
  Check(Reject(()=>b.Submit(T(0),S(buy,0,"b",Regime.Bull))),"duplicate_signal_rejected");
  Check(b.CompleteBar(T(1),Bar(0,100,100.2,99.9,100.1)).Count==0,"no_outcome_before_all_four_close");
  Check(!b.Submit(T(1),S(buy,1,"busy",Regime.Bull)),"busy_lane_rejected");
  var a=b.CompleteBar(T(2),Bar(1,100.1,103,100,102));Check(a.Count==2,"both_independent_lanes_settle");
  Check(a.All(x=>x.AvailableUtc==T(2)&&x.ClosedUtc<=x.AvailableUtc),"publish_only_after_bar_closed");
  Check(a.Single(x=>x.Key==buy).ReturnsR.All(x=>x>0),"buy_profit");
  Check(a.Single(x=>x.Key==sell).ReturnsR.All(x=>x<0),"sell_loss");
  Check(a.All(x=>x.ReturnsR.Length==4),"four_execution_paths");
  Check(Reject(()=>b.CompleteBar(T(3),Bar(1,100,101,99,100))),"duplicate_bar_rejected");
  var z=Run(2);var zz=Run(4);Check(z.Count==zz.Count&&z.Zip(zz).All(p=>p.First.Id==p.Second.Id&&p.First.ReturnsR.SequenceEqual(p.Second.ReturnsR)),"prefix_invariant");
  var k=new AdaptiveRanker(new RankConfig(MinGlobal:1,MinContext:1,Shrink:1,DownsidePenalty:0,MinProfitFactor:1));
  Check(k.Evaluate(T(0),buy,Regime.Bull,true).RiskScale==.25,"incumbent_warmup");
  Check(!k.Evaluate(T(0),sell,Regime.Bull,false).Allowed,"challenger_needs_samples");
  Check(Reject(()=>k.Publish(T(1),a[0])),"future_result_rejected");
  foreach(var x in a)k.Publish(T(2),x);
  Check(k.Evaluate(T(2),buy,Regime.Bull,false).GlobalSamples==0,"same_timestamp_not_visible");
  Check(k.Evaluate(T(3),buy,Regime.Bull,false).Allowed,"positive_module_allowed");
  Check(!k.Evaluate(T(3),sell,Regime.Bull,false).Allowed,"losing_module_rejected");
  Check(!k.Evaluate(T(3),buy,Regime.Shock,true).Allowed,"shock_entry_block");
  Check(Reject(()=>k.Publish(T(3),a[0])),"duplicate_result_rejected");
  Check(Reject(()=>k.Evaluate(T(2),buy,Regime.Bull,true)),"ranking_clock_rewind");
  Check(!k.Evaluate(T(300000),buy,Regime.Bull,false).Allowed,"stale_samples_expire");
  var gap=new ShadowBook(Specs());gap.Submit(T(0),S(buy,0,"g",Regime.Bull));gap.CompleteBar(T(2),Bar(1,100,101,99,100));
  Check(gap.Audit().MissingEntryBars==1,"missing_entry_not_reconstructed");
  Console.WriteLine("ALL_SHADOW_TESTS_PASSED; SYNTHETIC UNIT TESTS ONLY");
 }
}
