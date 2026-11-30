using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.Adaptive;

// Bounded, per-module, tick-driven shadow accounts. Modeled costs; no orders.
// Simultaneous counterfactual arms remain observable rather than suppressing each other.
public sealed record ModuleStats(int Module,string Symbol,long Signals,long Opens,long Closed,int Pending,int Samples,double Expectancy,double? ProfitFactor);
public sealed class MultiShadowBank {
 sealed record Spec(int Id,string Symbol,int Side,double Sl,double Tp,int Hold);
 sealed record Trade(long EntryMs,long DeadlineMs,double Entry,double Stop,double Target,double PlannedRisk);
 sealed class Arm {
  public readonly Spec S; public readonly List<Trade> Open=new();public readonly Queue<double> Returns=new();
  public long Signals,Opens,Closed;public Arm(Spec s){S=s;}
 }
 readonly Dictionary<int,Arm> arms=new(){
  {2,new(new(2,"EURUSD",1,.75,8,480))},{3,new(new(3,"EURUSD",1,1.25,4,480))},
  {4,new(new(4,"XAUUSD",-1,1.25,8,480))},{6,new(new(6,"EURUSD",1,.75,8,480))},
  {7,new(new(7,"EURUSD",-1,1.25,5,240))},{8,new(new(8,"XAUUSD",-1,1.25,8,480))},
  {9,new(new(9,"EURUSD",1,1.25,8,240))}
 };
 readonly Dictionary<string,long> last=new(StringComparer.Ordinal);
 static bool Valid(double bid,double ask)=>double.IsFinite(bid)&&double.IsFinite(ask)&&bid>0&&ask>=bid;
 static double Slip(string s)=>s=="EURUSD"?.00001:.05;
 static double Fee(string s)=>s=="EURUSD"?.00003:.03;
 public bool TryOpen(string symbol,SeedSignal q,long ms,double bid,double ask) {
  if(!arms.TryGetValue(q.Module,out var a)||a.S.Symbol!=symbol||a.S.Side!=q.Side)throw new ArgumentException("MODULE_SYMBOL_SIDE");
  a.Signals++;
  if(ms<q.At*60000||ms-q.At*60000>5000||!Valid(bid,ask)||last.TryGetValue(symbol,out var previous)&&ms<previous||q.Side*(bid-q.Anchor)<=0||a.Open.Count>=64)return false;
  double spread=ask-bid,slip=Slip(symbol),fee=Fee(symbol);
  double entry=(q.Side>0?ask:bid)+q.Side*slip,anchor=q.Anchor+(q.Side<0?spread:0);
  double dist=Math.Max(symbol=="EURUSD"?.00005:.5,Math.Max(a.S.Sl*q.Atr,q.Side*(entry-anchor)));
  double risk=dist+2*fee+slip;long end=Math.Min(ms+a.S.Hold*60000L,(q.At/1440*1440+1200)*60000);
  if(end<=ms||!double.IsFinite(risk)||risk<=0)return false;
  a.Open.Add(new(ms,end,entry,entry-q.Side*dist,entry+q.Side*a.S.Tp*dist,risk));a.Opens++;return true;
 }
 public void Mark(string symbol,long ms,double bid,double ask){
  if(!Valid(bid,ask)||last.TryGetValue(symbol,out var t)&&ms<t)return;last[symbol]=ms;
  foreach(var a in arms.Values){if(a.S.Symbol!=symbol)continue;int side=a.S.Side;
   for(int i=a.Open.Count-1;i>=0;i--){var p=a.Open[i];if(ms<=p.EntryMs)continue;
    double q=side>0?bid:ask;bool stop=side*(q-p.Stop)<=0,target=side*(q-p.Target)>=0;
    if(!stop&&!target&&ms<p.DeadlineMs)continue;
    double exit=(target?p.Target:q)-side*Slip(symbol),net=side*(exit-p.Entry)-2*Fee(symbol);
    a.Returns.Enqueue(net/p.PlannedRisk);while(a.Returns.Count>128)a.Returns.Dequeue();a.Open.RemoveAt(i);a.Closed++;
   }
  }
 }
 public ModuleStats[] Status()=>arms.Values.OrderBy(x=>x.S.Id).Select(a=>new ModuleStats(a.S.Id,a.S.Symbol,a.Signals,a.Opens,a.Closed,a.Open.Count,a.Returns.Count,a.Returns.Count==0?0:a.Returns.Average(),-a.Returns.Where(x=>x<0).Sum()>0?a.Returns.Where(x=>x>0).Sum()/-a.Returns.Where(x=>x<0).Sum():null)).ToArray();
}
