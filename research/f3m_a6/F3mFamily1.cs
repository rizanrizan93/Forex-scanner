using System;
using System.Collections.Generic;
using System.Linq;

// SOURCE15 family1 only: pinned CP17 source. No other families or broker execution.
// OnOpen establishes the existence of the current entry minute before seeing its H/L/C.
// Only prior closed M1 bars feed the higher timeframes. Gaps are not filled.
internal sealed class F3mFamily1 {
 internal readonly record struct Signal(DateTime At,int Side,double Atr,double Anchor);
 sealed class Bucket {
  internal DateTime Start;
  internal double O,H,L,C;
  internal int Count;
  internal Bucket(DateTime start,double o,double h,double l,double c){Start=start;O=o;H=h;L=l;C=c;Count=1;}
  internal void Add(double h,double l,double c){H=Math.Max(H,h);L=Math.Min(L,l);C=c;Count++;}
 }
 sealed class Frame {
  internal readonly int Tf,Look;
  readonly Queue<double> priorAtr=new(),priorHigh=new(),priorLow=new();
  internal Bucket? Active;
  internal DateTime Available;
  internal int Count,Total,Trend;
  internal double Atr,E20,E80,PrevClose;
  double top,bottom,median,prevAtr;
  internal Frame(int tf,int look){Tf=tf;Look=look;}
  internal void Ingest(DateTime at,double o,double h,double l,double c){
   var start=new DateTime(at.Ticks/(Tf*TimeSpan.TicksPerMinute)*(Tf*TimeSpan.TicksPerMinute),DateTimeKind.Utc);
   if(Active==null)Active=new(start,o,h,l,c);
   else{if(start!=Active.Start)throw new InvalidOperationException("A6B_FRAME_CLOCK");Active.Add(h,l,c);}
  }
  static double Ewm(double prev,double x,double a)=>prev==x?prev:(1-a)*prev+a*x;
  internal Bucket? Seal(DateTime at){
   var b=Active;if(b==null||b.Start.AddMinutes(Tf)>at)return null;
   Active=null;Available=b.Start.AddMinutes(Tf);Count=b.Count;
   prevAtr=Atr;
   top=Look>0&&priorHigh.Count==Look?priorHigh.Max():double.NaN;
   bottom=Look>0&&priorLow.Count==Look?priorLow.Min():double.NaN;
   if(priorAtr.Count>=50){var a=priorAtr.OrderBy(x=>x).ToArray();median=a.Length%2==1?a[a.Length/2]:(a[a.Length/2-1]+a[a.Length/2])/2;}
   else median=double.NaN;
   double pc=Total==0?b.O:PrevClose;
   double tr=Math.Max(b.H-b.L,Math.Max(Math.Abs(b.H-pc),Math.Abs(b.L-pc)));
   Atr=Total==0?tr:Ewm(Atr,tr,1d/14);
   E20=Total==0?b.C:Ewm(E20,b.C,2d/21);
   E80=Total==0?b.C:Ewm(E80,b.C,2d/81);
   PrevClose=b.C;Total++;Trend=Math.Sign(E20-E80);
   priorAtr.Enqueue(Atr);if(priorAtr.Count>60)priorAtr.Dequeue();
   if(Look>0){
    priorHigh.Enqueue(b.H);if(priorHigh.Count>Look)priorHigh.Dequeue();
    priorLow.Enqueue(b.L);if(priorLow.Count>Look)priorLow.Dequeue();
   }
   return b;
  }
  internal int TrendAt(DateTime t)=>Available!=default&&Available<=t&&t-Available<=TimeSpan.FromMinutes(2*Tf)&&Count==Tf?Trend:0;
  internal Signal? Candidate(DateTime t,Bucket? b,int h1,int h4){
   if(b==null||Available!=t||Count!=Tf||Total<101||!(Atr>0))return null;
   double comp=Tf==60?.85:.65,lim=Tf==60?.5:.65,body=b.C-b.O;
   if(!(prevAtr<comp*median))return null;
   bool Eligible(int side)=>Tf==60?(h1==side||h4==side):h4==side;
   if(b.C>top+.05*Atr&&body>lim*Atr&&Eligible(1))return new(t,1,Atr,b.L-.03*Atr);
   if(b.C<bottom-.05*Atr&&body< -lim*Atr&&Eligible(-1))return new(t,-1,Atr,b.H+.03*Atr);
   return null;
  }
 }
 readonly Frame h4=new(240,0),h1=new(60,16),m30=new(30,8);
 DateTime last,openAt;
 internal Signal? Open(DateTime at){
  if(at.Kind!=DateTimeKind.Utc||at.Ticks%TimeSpan.TicksPerMinute!=0||openAt!=default||at<=last)throw new ArgumentException("A6B_OPEN_CLOCK");
  openAt=at;
  h4.Seal(at);var a=h1.Seal(at);var b=m30.Seal(at);
  if(at.Year<2012||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||at.Hour<6||at.Hour>=17)return null;
  int t1=h1.TrendAt(at),t4=h4.TrendAt(at);
  // Source concatenates 60m before 30m, stable dedup by timestamp, THEN removes buys.
  var s=h1.Candidate(at,a,t1,t4)??m30.Candidate(at,b,t1,t4);
  return s.HasValue&&s.Value.Side==-1?s:null;
 }
 internal void Close(DateTime at,double o,double h,double l,double c,DateTime observed){
  if(at!=openAt||openAt==default||observed.Kind!=DateTimeKind.Utc||observed<at.AddMinutes(1)||
     !double.IsFinite(o)||!double.IsFinite(h)||!double.IsFinite(l)||!double.IsFinite(c)||l<=0||h<Math.Max(o,c)||l>Math.Min(o,c))
     throw new ArgumentException("A6B_CLOSE_CLOCK_OR_GEOMETRY");
  h4.Ingest(at,o,h,l,c);h1.Ingest(at,o,h,l,c);m30.Ingest(at,o,h,l,c);
  last=at;openAt=default;
 }
}
