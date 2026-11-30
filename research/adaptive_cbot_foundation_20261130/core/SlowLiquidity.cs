using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.Adaptive;

// Closed-bar implementations of modules 2, 3, 4. Raw signals, before shared-wallet arbitration.
public sealed class SlowLiquidity {
 sealed class Bar {
  public long Start;public int Count;public double O,H,L,C;
  public void Add(Minute m,long start){if(Count==0){Start=start;O=m.Open;H=m.High;L=m.Low;}else{if(Start!=start)throw new InvalidOperationException("UNCLOSED_BUCKET");H=Math.Max(H,m.High);L=Math.Min(L,m.Low);}C=m.Close;Count++;}
 }
 readonly int module,tf,lb,side;readonly Bar h4=new(),bar=new();
 readonly Queue<double> priorAtr=new(),barAtr=new(),highs=new(),lows=new();
 long last=long.MinValue,end4=long.MinValue;int n4,n,count4,breakIndex=int.MinValue;
 double a4,fast,slow,pc4,strength,vol=double.NaN,atr,pc,breakEdge;
 public SlowLiquidity(int module){this.module=module;(tf,lb,side)=module switch{2=>(60,8,1),3=>(120,32,1),4=>(30,32,-1),_=>throw new ArgumentException("MODULE")};}
 static double Tr(Bar b,double p)=>Math.Max(b.H-b.L,Math.Max(Math.Abs(b.H-p),Math.Abs(b.L-p)));
 static void Push(Queue<double> q,double v,int cap){q.Enqueue(v);while(q.Count>cap)q.Dequeue();}
 static double Median(Queue<double> q){var a=q.OrderBy(x=>x).ToArray();return (a[(a.Length-1)/2]+a[a.Length/2])/2;}
 public SeedSignal? PushClosed(Minute b,long nextOpen){
  if(b.At<=last||nextOpen<=b.At||!new[]{b.Open,b.High,b.Low,b.Close}.All(x=>double.IsFinite(x)&&x>0)||b.Low>Math.Min(b.Open,b.Close)||b.High<Math.Max(b.Open,b.Close))throw new ArgumentException("INVALID_OR_REWOUND_M1");
  last=b.At;h4.Add(b,b.At/240*240);bar.Add(b,b.At/tf*tf);
  if(nextOpen>=h4.Start+240){
   double tr=Tr(h4,n4==0?h4.O:pc4);
   a4=n4==0?tr:(1d-1d/14)*a4+tr/14;fast=n4==0?h4.C:(1d-2d/21)*fast+2d/21*h4.C;slow=n4==0?h4.C:(1d-2d/81)*slow+2d/81*h4.C;
   pc4=h4.C;n4++;count4=h4.Count;end4=h4.Start+240;strength=a4>0?(fast-slow)/a4:double.NaN;
   vol=priorAtr.Count>=40?a4/Median(priorAtr):double.NaN;Push(priorAtr,a4,60);h4.Count=0;
  }
  if(nextOpen<bar.Start+tf)return null;
  long at=bar.Start+tf;double prevAtr=atr;double trbar=Tr(bar,n==0?bar.O:pc);atr=n==0?trbar:(1d-1d/14)*atr+trbar/14;
  double pos=bar.H>bar.L?(bar.C-bar.L)/(bar.H-bar.L):double.NaN;double body=bar.C-bar.O;
  var utc=DateTimeOffset.FromUnixTimeSeconds(at*60);
  bool common=nextOpen==at&&bar.Count==tf&&utc.DayOfWeek!=DayOfWeek.Saturday&&utc.DayOfWeek!=DayOfWeek.Sunday&&utc.Hour>=6&&utc.Hour<18&&n4>=81&&count4==240&&at-end4>=0&&at-end4<=480&&double.IsFinite(strength)&&double.IsFinite(vol)&&n>=160&&atr>0&&side*strength>.7&&vol<1.7&&highs.Count==lb;
  double edge=highs.Count==lb?(side==1?highs.Max():lows.Min()):double.NaN;
  bool breakout=barAtr.Count>=50&&side*(bar.C-edge)>.05*atr&&side*body>.35*atr&&prevAtr<.85*Median(barAtr);
  bool retest=breakIndex!=int.MinValue&&n-breakIndex<=4&&(side==1?bar.L<=breakEdge+.15*atr:bar.H>=breakEdge-.15*atr)&&side*(bar.C-breakEdge)>.05*atr&&side*body>0&&(side==1?pos>.6:pos<.4);
  bool sweep=highs.Count==lb&&bar.L<lows.Min()&&bar.C>lows.Min()&&pos>.7&&body>0;
  bool test=module==2?sweep:module==3?breakout:retest;
  SeedSignal? result=common&&test?new(at,module,side,atr,side==1?bar.L-.03*atr:bar.H+.03*atr,strength):null;
  if(breakout){breakIndex=n;breakEdge=edge;}
  Push(highs,bar.H,lb);Push(lows,bar.L,lb);Push(barAtr,atr,60);n++;pc=bar.C;bar.Count=0;return result;
 }
}
