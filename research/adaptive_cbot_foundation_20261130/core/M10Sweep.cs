using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.Adaptive;

// Closed M1 -> M10 / H4 streaming generator. Raw signals only.
// Preserve all simultaneous candidates; archived portfolio merge is a separate policy.
public sealed class M10Sweep {
 sealed class Bar {
  public long Start;public int Count;public double O,H,L,C;
  public void Add(Minute m,long start){if(Count==0){Start=start;O=m.Open;H=m.High;L=m.Low;}else{if(Start!=start)throw new InvalidOperationException("UNCLOSED_BUCKET");H=Math.Max(H,m.High);L=Math.Min(L,m.Low);}C=m.Close;Count++;}
 }
 readonly bool gold;readonly Bar h4=new(),m10=new();
 readonly Queue<double> priorAtr=new(),highs=new(),lows=new();
 long last=long.MinValue,end4=long.MinValue;int n4,n10,count4;
 double a4,fast,slow,pc4,strength,vol=double.NaN,a10,pc10;
 public M10Sweep(bool gold){this.gold=gold;}
 static double Tr(Bar b,double p)=>Math.Max(b.H-b.L,Math.Max(Math.Abs(b.H-p),Math.Abs(b.L-p)));
 static void Push(Queue<double> q,double v,int cap){q.Enqueue(v);while(q.Count>cap)q.Dequeue();}
 static double Median(Queue<double> q){var a=q.OrderBy(x=>x).ToArray();return (a[(a.Length-1)/2]+a[a.Length/2])/2;}
 public SeedSignal? PushClosed(Minute b,long nextOpen){
  if(b.At<=last||nextOpen<=b.At||!new[]{b.Open,b.High,b.Low,b.Close}.All(x=>double.IsFinite(x)&&x>0)||b.Low>Math.Min(b.Open,b.Close)||b.High<Math.Max(b.Open,b.Close))throw new ArgumentException("INVALID_OR_REWOUND_M1");
  last=b.At;h4.Add(b,b.At/240*240);m10.Add(b,b.At/10*10);
  if(nextOpen>=h4.Start+240){
   double tr=Tr(h4,n4==0?h4.O:pc4);
   a4=n4==0?tr:(1d-1d/14)*a4+tr/14;fast=n4==0?h4.C:(1d-2d/21)*fast+2d/21*h4.C;slow=n4==0?h4.C:(1d-2d/81)*slow+2d/81*h4.C;
   pc4=h4.C;n4++;count4=h4.Count;end4=h4.Start+240;strength=a4>0?(fast-slow)/a4:double.NaN;
   vol=priorAtr.Count>=40?a4/Median(priorAtr):double.NaN;Push(priorAtr,a4,60);h4.Count=0;
  }
  if(nextOpen<m10.Start+10)return null;
  long at=m10.Start+10;double tr10=Tr(m10,n10==0?m10.O:pc10);a10=n10==0?tr10:(1d-1d/14)*a10+tr10/14;
  double pos=m10.H>m10.L?(m10.C-m10.L)/(m10.H-m10.L):double.NaN;
  var utc=DateTimeOffset.FromUnixTimeSeconds(at*60);
  bool common=nextOpen==at&&m10.Count==10&&utc.DayOfWeek!=DayOfWeek.Saturday&&utc.DayOfWeek!=DayOfWeek.Sunday&&utc.Hour>=7&&utc.Hour<16&&n4>=81&&count4==240&&at-end4>=0&&at-end4<=480&&double.IsFinite(strength)&&double.IsFinite(vol)&&n10>=160&&a10>0&&highs.Count==12;
  SeedSignal? result=null;
  if(common){
   bool sell=m10.H>highs.Max()&&m10.C<highs.Max()&&pos<.3&&m10.C<m10.O;
   bool buy=m10.L<lows.Min()&&m10.C>lows.Min()&&pos>.7&&m10.C>m10.O;
   if(gold&&sell&&-strength>.7&&vol<1.7)result=new(at,8,-1,a10,m10.H+.03*a10,strength);
   if(!gold&&Math.Abs(strength)<.7&&vol<1.4){
    if(buy)result=new(at,6,1,a10,m10.L-.03*a10,strength);
    else if(sell)result=new(at,7,-1,a10,m10.H+.03*a10,strength);
   }
  }
  Push(highs,m10.H,12);Push(lows,m10.L,12);n10++;pc10=m10.C;m10.Count=0;return result;
 }
}
