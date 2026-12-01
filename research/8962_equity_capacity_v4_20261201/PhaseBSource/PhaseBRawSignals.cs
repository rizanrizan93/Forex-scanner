using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.Research.V3;
// Closed aggregate input only. No fixed calendar-year rule in the live evaluator.
// Historical verification may specify the original indicator warmup and first entry boundary.
public sealed record ClosedBar(DateTime AtUtc,double Open,double High,double Low,double Close,int Count,int Minutes) {
 public DateTime AvailableUtc=>AtUtc.AddMinutes(Minutes);
}
public sealed record RawPhaseBSignal(DateTime At,string Origin,int Side,double Atr,double Reference,double Sl,double Tp,int Hold);
public static class PhaseBRawSignals {
 public const string XauH2="XAU_H2_COMPRESS32",XauH4Sweep="XAU_H4_SWEEP16_D1",XauH4Trend="XAU_H4_TREND24_D1",BtcH4="BTC_H4_BULL_COMPRESS32";
 static void Verify(IReadOnlyList<ClosedBar> bars,int minutes,DateTime now){
   DateTime last=DateTime.MinValue;
   foreach(var b in bars){
     if(b.AtUtc.Kind!=DateTimeKind.Utc||b.AtUtc<=last||b.AvailableUtc>now||b.Minutes!=minutes||b.Count<1||b.Count>minutes||
       !double.IsFinite(b.Open)||!double.IsFinite(b.High)||!double.IsFinite(b.Low)||!double.IsFinite(b.Close)||
       b.Low<=0||b.High<Math.Max(b.Open,b.Close)||b.Low>Math.Min(b.Open,b.Close))throw new ArgumentException("invalid/unfinished aggregate");
     last=b.AtUtc;
   }
 }
 static bool Session(DateTime at,int fridayClose)=>at.DayOfWeek is not DayOfWeek.Saturday and not DayOfWeek.Sunday&&!(at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=fridayClose);
 static double TR(ClosedBar b,double pc)=>Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
 static (double Hi,double Lo) Window(IReadOnlyList<ClosedBar>b,int i,int n){
   double hi=double.NegativeInfinity,lo=double.PositiveInfinity;
   for(int k=i-n;k<i;k++){hi=Math.Max(hi,b[k].High);lo=Math.Min(lo,b[k].Low);}return(hi,lo);
 }
 public static RawPhaseBSignal[] Xau(IReadOnlyList<ClosedBar> h2,IReadOnlyList<ClosedBar> h4,IReadOnlyList<ClosedBar> d1,DateTime now,DateTime firstEntry){
   Verify(h2,120,now);Verify(h4,240,now);Verify(d1,1440,now);
   var trends=new int[d1.Count];double f=0,s=0;
   for(int i=0;i<d1.Count;i++){
     double c=d1[i].Close;f=i==0?c:f+(c-f)*2/21;s=i==0?c:s+(c-s)*2/81;trends[i]=i>=79?Math.Sign(f-s):0;
   }
   var output=new List<RawPhaseBSignal>();
   void Add(IReadOnlyList<ClosedBar> b,int look,string origin,bool sweep){
     int j=-1;double atr=0;
     for(int i=0;i<b.Count;i++){
       var q=b[i];double tr=TR(q,i==0?q.Open:b[i-1].Close);
       atr=i==0?tr:atr+(tr-atr)*2/15;DateTime at=q.AvailableUtc;
       while(j+1<d1.Count&&d1[j+1].AvailableUtc<=at)j++;
       if(i<look||at<firstEntry||q.Count!=q.Minutes||!double.IsFinite(atr)||atr<=0||!Session(at,20))continue;
       var (hi,lo)=Window(b,i,look);
       bool ok=sweep?j>=0&&trends[j]>0&&q.Low<lo-.05*atr&&q.Close>lo+.05*atr&&q.Close>q.Open:hi-lo<4*atr&&q.Close>hi+.025*atr&&q.Close>q.Open;
       if(ok)output.Add(new(at,origin,1,atr,q.Close,sweep?2:1.5,sweep?6:4,sweep?2880:1440));
     }
   }
   Add(h2,32,XauH2,false);Add(h4,16,XauH4Sweep,true);
   double a=0,f12=0,s48=0;int dj=-1;
   for(int i=0;i<h4.Count;i++){
     var q=h4[i];double tr=TR(q,i==0?q.Open:h4[i-1].Close);
     a=i==0?tr:a+(tr-a)*2/15;f12=i==0?q.Close:f12+(q.Close-f12)*2/13;s48=i==0?q.Close:s48+(q.Close-s48)*2/49;
     DateTime at=q.AvailableUtc;while(dj+1<d1.Count&&d1[dj+1].AvailableUtc<=at)dj++;
     if(i<48||dj<79||trends[dj]<=0||f12<=s48||q.Count<180||at<firstEntry||!Session(at,20))continue;
     if(a>0&&q.Close>Window(h4,i,24).Hi+.025*a&&q.Close>q.Open)output.Add(new(at,XauH4Trend,1,a,q.Close,1.5,4,4320));
   }
   return output.OrderBy(x=>x.At).ThenBy(x=>x.Origin,StringComparer.Ordinal).ToArray();
 }
 public static RawPhaseBSignal[] Btc(IReadOnlyList<ClosedBar> h4,DateTime now,DateTime firstEntry){
   Verify(h4,240,now);double atr=0;var result=new List<RawPhaseBSignal>();
   for(int i=0;i<h4.Count;i++){
     var b=h4[i];double tr=TR(b,i==0?b.Open:h4[i-1].Close);
     atr=i==0?tr:atr+(tr-atr)*(2d/15);
     DateTime at=b.AvailableUtc;if(i<32||b.Count!=240||!double.IsFinite(atr)||atr<=0||at<firstEntry||!Session(at,22))continue;
     var(hi,lo)=Window(h4,i,32);if(hi-lo<4*atr&&b.Close>hi+.025*atr&&b.Close>b.Open)result.Add(new(at,BtcH4,1,atr,b.Close,2,8,4320));
   }
   return result.ToArray();
 }
}
