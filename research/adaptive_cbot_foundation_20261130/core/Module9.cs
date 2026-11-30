using System;
using System.Collections.Generic;
using System.Linq;

namespace Rizan.Adaptive;

// Module 9 of 8952: EURUSD M15 Asia-range retest, H4 range filter.
// Causal UTC M1 aggregation; no tape, no future OHLC, no calendar-year selection.
public readonly record struct Minute(long At,double Open,double High,double Low,double Close);
public readonly record struct SeedSignal(long At,int Module,int Side,double Atr,double Anchor,double H4Strength);
public sealed class Module9 {
 sealed class Bucket {
  public long Start; public int Count; public double O,H,L,C;
  public void Add(Minute m,long start) {
   if(Count==0){Start=start;O=m.Open;H=m.High;L=m.Low;}
   else{if(Start!=start)throw new InvalidOperationException("BUCKET_UNCLOSED");H=Math.Max(H,m.High);L=Math.Min(L,m.Low);}
   C=m.Close;Count++;
  }
 }
 readonly Bucket m15=new(),h4=new(),asia=new();
 long last=long.MinValue,asiaDay=long.MinValue,h4End=long.MinValue;
 int n4,h4Count,n15,breakIndex=int.MinValue;
 double h4Atr,h4Fast,h4Slow,h4Close,h4Strength,m15Atr,prevClose,asiaHigh,breakEdge;
 public long LastMinute=>last;
 public int H4Bars=>n4;
 public double H4Strength=>h4Strength;
 public string Regime=>n4<81?"WARMUP":Math.Abs(h4Strength)<.9?"RANGE":h4Strength>0?"BULL":"BEAR";
 static long Floor(long x,int n)=>x/n*n;
 static bool Finite(double v)=>double.IsFinite(v)&&v>0;
 static double TR(Bucket b,double prev)=>Math.Max(b.H-b.L,Math.Max(Math.Abs(b.H-prev),Math.Abs(b.L-prev)));
 public SeedSignal? PushClosed(Minute b,long nextOpen) {
  if(b.At<=last||nextOpen<=b.At||!Finite(b.Open)||!Finite(b.High)||!Finite(b.Low)||!Finite(b.Close)||b.Low>Math.Min(b.Open,b.Close)||b.High<Math.Max(b.Open,b.Close))throw new ArgumentException("INVALID_OR_REWOUND_M1");
  last=b.At;long day=Floor(b.At,1440);
  h4.Add(b,Floor(b.At,240));m15.Add(b,Floor(b.At,15));
  if(b.At-day<360)asia.Add(b,day);
  if(asia.Count>0&&nextOpen>=asia.Start+360) {
   if(asia.Count>=300){asiaDay=asia.Start;asiaHigh=asia.H;}
   asia.Count=0;
  }
  if(nextOpen>=h4.Start+240){
   double tr=TR(h4,n4==0?h4.O:h4Close);
   h4Atr=n4==0?tr:(13*h4Atr+tr)/14;
   h4Fast=n4==0?h4.C:h4Fast+2d/21*(h4.C-h4Fast);
   h4Slow=n4==0?h4.C:h4Slow+2d/81*(h4.C-h4Slow);
   h4Close=h4.C;n4++;h4End=h4.Start+240;h4Count=h4.Count;
   h4Strength=h4Atr>0?(h4Fast-h4Slow)/h4Atr:0;h4.Count=0;
  }
  if(nextOpen<m15.Start+15)return null;
  double a=TR(m15,n15==0?m15.O:prevClose);
  m15Atr=n15==0?a:(13*m15Atr+a)/14;
  long at=m15.Start+15;double body=m15.C-m15.O;
  double pos=m15.H>m15.L?(m15.C-m15.L)/(m15.H-m15.L):double.NaN;
  bool prior=n15>0&&breakIndex!=int.MinValue&&n15-breakIndex<=4&&breakEdge==asiaHigh;
  bool retest=prior&&m15.L-breakEdge<.15*m15Atr&&m15.C-breakEdge>.02*m15Atr&&body>.1*m15Atr&&pos>.6;
  bool br=asiaDay!=long.MinValue&&n15>0&&m15.C-asiaHigh>.05*m15Atr&&prevClose<=asiaHigh&&body>.4*m15Atr&&pos>.65;
  var utc=DateTimeOffset.FromUnixTimeSeconds(at*60);
  bool eligible=nextOpen==at&&m15.Count==15&&utc.DayOfWeek!=DayOfWeek.Saturday&&utc.DayOfWeek!=DayOfWeek.Sunday&&utc.Hour>=7&&utc.Hour<17&&asiaDay==Floor(at,1440)&&at-(asiaDay+360)<=660&&n4>=81&&h4Count==240&&at-h4End>=0&&at-h4End<=480&&Math.Abs(h4Strength)<.9&&m15Atr>0;
  SeedSignal? sig=eligible&&retest?new(at,9,1,m15Atr,m15.L-.05*m15Atr,h4Strength):null;
  if(br){breakIndex=n15;breakEdge=asiaHigh;}
  prevClose=m15.C;n15++;m15.Count=0;return sig;
 }
}

// Tick-driven shadow execution only; all observations are based on bid/ask actually received.
// Different cost model from archived synthetic M1 scenarios; never represents live execution.
public sealed class ShadowBook {
 sealed record Trade(long Open,long Deadline,double Entry,double Stop,double Target,double RiskUnit);
 readonly List<Trade> open=new();readonly Queue<double> settled=new();
 public int Count=>settled.Count; public int Pending=>open.Count; public long ClosedTotal{get;private set;}
 public double Expectancy=>settled.Count==0?0:settled.Average();
 public double ProfitFactor {get{double loss=-settled.Where(x=>x<0).Sum();return loss>0?settled.Where(x=>x>0).Sum()/loss:0;}}
 public string Admission=>Count<16?"WARMUP":Expectancy>0?"SHADOW_EDGE_POSITIVE":"SHADOW_EDGE_NONPOSITIVE";
 long lastQuote=long.MinValue;
 static bool Quote(double bid,double ask)=>double.IsFinite(bid)&&double.IsFinite(ask)&&bid>0&&ask>=bid;
 public bool TryOpen(SeedSignal s,long now,double bid,double ask) {
  if(now<s.At*60||now-s.At*60>5||now<lastQuote||!Quote(bid,ask)||bid<=s.Anchor||open.Count>=64)return false;
  double entry=ask+.00001,dist=Math.Max(.00005,Math.Max(1.25*s.Atr,entry-s.Anchor));
  double risk=dist+.00007+entry*.00002*480/1440;
  if(!double.IsFinite(risk)||risk<=0)return false;
  long end=Math.Min(now+480*60,(s.At/1440*1440+1200)*60);
  if(end<=now)return false;
  open.Add(new(now,end,entry,entry-dist,entry+8*dist,risk));return true;
 }
 public void Mark(long now,double bid,double ask){
  if(now<lastQuote||!Quote(bid,ask))return;lastQuote=now;
  for(int i=open.Count-1;i>=0;i--){var p=open[i];if(now<=p.Open)continue;
   if(bid>p.Stop&&bid<p.Target&&now<p.Deadline)continue;
   double exit=bid>=p.Target?p.Target:bid-.00001;
   double net=exit-p.Entry-.00006-p.Entry*.00002*(now-p.Open)/86400;
   settled.Enqueue(net/p.RiskUnit);while(settled.Count>128)settled.Dequeue();open.RemoveAt(i);ClosedTotal++;
  }
 }
}
