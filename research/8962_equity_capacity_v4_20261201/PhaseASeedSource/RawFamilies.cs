using System;
using System.Collections.Generic;
using System.Linq;

namespace Rizan.Research.Seed;
// Original seven additional Phase-A families from signal_generators.py.
// Raw candidates only. No historical admission masks, risk codes, or future bars.
public sealed record Bar(DateTime At,double O,double H,double L,double C,int N,int Minutes){
 public DateTime Available=>At.AddMinutes(Minutes);
}
public sealed record Reference(DateTime Available,double H,double L);
public sealed record SeedRaw(DateTime At,int Id,int Symbol,int Side,double Atr,double Anchor);
public static class RawFamilies{
 sealed record F(Bar B,double Atr,double Strength,double Vr,double Efficiency);
 static double Median(List<F> a,int i,int n,int min){
   var v=a.Skip(Math.Max(0,i-n)).Take(Math.Min(i,n)).Select(x=>x.Atr).OrderBy(x=>x).ToArray();
   if(v.Length<min)return double.NaN;
   return v.Length%2==1?v[v.Length/2]:(v[v.Length/2-1]+v[v.Length/2])/2;
 }
 static List<F> Features(IReadOnlyList<Bar> a,int window,int min){
   var output=new List<F>();double atr=0,fast=0,slow=0;
   for(int i=0;i<a.Count;i++){
      var b=a[i];double pc=i==0?b.O:a[i-1].C;
      double tr=Math.Max(b.H-b.L,Math.Max(Math.Abs(b.H-pc),Math.Abs(b.L-pc)));
      atr=i==0?tr:(1-1d/14)*atr+tr/14;
      fast=i==0?b.C:(1-2d/21)*fast+2d/21*b.C;
      slow=i==0?b.C:(1-2d/81)*slow+2d/81*b.C;
      double vr=atr/Median(output,i,window,min),eff=double.NaN;
      if(i>=20){double total=0;for(int j=i-19;j<=i;j++)total+=Math.Abs(a[j].C-a[j-1].C);eff=Math.Abs(b.C-a[i-20].C)/total;}
      output.Add(new(b,atr,(fast-slow)/atr,vr,eff));
   }return output;
 }
 static bool Common(F f,F? h,int j,DateTime start,DateTime stop,int hour){
    var b=f.B;var t=b.Available;
    return b.N==b.Minutes&&t>=start&&t<stop&&t.DayOfWeek is not DayOfWeek.Saturday and not DayOfWeek.Sunday&&t.Hour>=hour&&t.Hour<17&&
       j>=80&&h!=null&&h.B.N==240&&(t-h.B.Available).TotalMinutes<=480&&f.Atr>0&&double.IsFinite(h.Strength)&&double.IsFinite(h.Vr)&&double.IsFinite(h.Efficiency);
 }
 static int Cursor(IReadOnlyList<F> h,int j,DateTime t){while(j+1<h.Count&&h[j+1].B.Available<=t)j++;return j;}
 static double Cp(Bar b)=>(b.C-b.L)/(b.H-b.L);
 public static SeedRaw[] Open(IReadOnlyList<Bar> m15,IReadOnlyList<Bar> h1,IReadOnlyList<Bar> h4,IReadOnlyList<Reference> open,IReadOnlyList<Reference> daily,int symbol,DateTime start,DateTime stop){
   var ht=Features(h4,80,60);var output=new List<SeedRaw>();
   void Run(IReadOnlyList<Bar> src,IReadOnlyList<Reference> refs,int id,bool failed,bool low,bool isOpen){
     var a=Features(src,80,60);int j=-1,k=-1;const int side=-1;
     for(int i=0;i<a.Count;i++){
       var f=a[i];var b=f.B;DateTime t=b.Available;j=Cursor(ht,j,t);while(k+1<refs.Count&&refs[k+1].Available<=t)k++;
       F? h=j>=0?ht[j]:null;
       if(!Common(f,h,j,start,stop,8)||k<0)continue;
       var r=refs[k];if((t-r.Available).TotalMinutes>(isOpen?540:4320)||isOpen&&t.Date!=r.Available.Date)continue;
       double edge=r.H,atr=f.Atr,pos=1-Cp(b),body=b.C-b.O;
       bool good=failed?i>0&&side*(a[i-1].B.C-edge)<-.05*atr&&side*(b.C-edge)>.05*atr&&side*body>.35*atr&&pos>.65:
          side*(b.H-edge)<-.04*atr&&side*(b.C-edge)>.04*atr&&side*body>.08*atr&&pos>.65;
       bool regime=low?Math.Abs(h!.Strength)<1.2&&h.Vr<1&&h.Efficiency<.4:Math.Abs(h!.Strength)<1.2&&h.Vr<1.5&&h.Efficiency<.45;
       if(good&&regime)output.Add(new(t,id,symbol,side,atr,b.H+.05*atr));
     }
   }
   if(symbol==1){Run(m15,open,10,true,true,true);Run(m15,open,11,false,true,true);}
   else{Run(m15,open,15,true,false,true);Run(h1,daily,16,false,true,false);}
   return output.ToArray();
 }
 static (double OwnSd,double PeerSd,double Corr) Stats(double[] own,double[] peer,int i){
   // pandas rolling std each series independently; paired rolling corr on complete pairs.
   int begin=Math.Max(0,i-80),no=0,np=0,n=0;double so=0,sp=0,sqo=0,sqp=0,ao=0,ap=0,ao2=0,ap2=0,cross=0;
   for(int j=begin;j<i;j++){
     double x=own[j],y=peer[j];bool xo=double.IsFinite(x),yp=double.IsFinite(y);
     if(xo){no++;so+=x;sqo+=x*x;}if(yp){np++;sp+=y;sqp+=y*y;}
     if(xo&&yp){n++;ao+=x;ap+=y;ao2+=x*x;ap2+=y*y;cross+=x*y;}
   }
   double os=no>=60?Math.Sqrt(Math.Max(0,(sqo-so*so/no)/(no-1))):double.NaN;
   double ps=np>=60?Math.Sqrt(Math.Max(0,(sqp-sp*sp/np)/(np-1))):double.NaN;
   double corr=n>=60?(cross-ao*ap/n)/Math.Sqrt((ao2-ao*ao/n)*(ap2-ap*ap/n)):double.NaN;
   return(os,ps,corr);
 }
 public static SeedRaw[] Cross(IReadOnlyList<Bar> m15,IReadOnlyList<Bar> peer15,IReadOnlyList<Bar> h4,int symbol,DateTime start,DateTime stop){
   var a=Features(m15,60,40);var ht=Features(h4,60,40);var peer=peer15.ToDictionary(b=>b.Available);
   int count=a.Count;var o=new double[count];var p=new double[count];var pc=new double[count];var ema=new double[count];var pn=new int[count];
   for(int i=0;i<count;i++){
     var b=a[i].B;if(peer.TryGetValue(b.Available,out var q)){pc[i]=q.C;pn[i]=q.N;}else pc[i]=double.NaN;
     o[i]=i>=8?Math.Log(b.C/a[i-8].B.C):double.NaN;p[i]=i>=8?Math.Log(pc[i]/pc[i-8]):double.NaN;
     ema[i]=i==0?b.C:(1-2d/21)*ema[i-1]+2d/21*b.C;
   }
   var output=new List<SeedRaw>();int j=-1;
   for(int i=12;i<count;i++){
     var f=a[i];var b=f.B;var t=b.Available;j=Cursor(ht,j,t);F? h=j>=0?ht[j]:null;
     if(!Common(f,h,j,start,stop,6)||pn[i]!=15)continue;
     var(os,ps,corr)=Stats(o,p,i);double z=o[i]/os-p[i]/ps;if(!double.IsFinite(z)||!(corr>.2))continue;
     void Test(int id,int side,bool sweep,bool low){
       double pos=side==1?Cp(b):1-Cp(b),atr=f.Atr,body=b.C-b.O,ext=side==1?b.L:b.H;
       double edge=side==1?m15.Skip(i-12).Take(12).Min(x=>x.L):m15.Skip(i-12).Take(12).Max(x=>x.H);
       bool wick=side*(ext-edge)<0&&side*(b.C-edge)>0&&pos>.65&&side*body>0;
       bool reclaim=side*(b.C-ema[i])>0&&side*(m15[i-1].C-ema[i-1])<0&&pos>.65&&side*body>.15*atr;
       bool div=side*z< -1&&side*p[i]>0;
       bool regime=low?h!.Vr<1&&Math.Abs(h.Strength)<2:Math.Abs(h!.Strength)<1.2&&h.Vr<1.3&&h.Efficiency<.45;
       if((sweep?wick:reclaim)&&div&&regime)output.Add(new(t,id,symbol,side,atr,side==1?b.L-.05*atr:b.H+.05*atr));
     }
     if(symbol==1)Test(12,-1,false,true);else{Test(13,1,false,true);Test(14,-1,true,false);}
   }
   return output.ToArray();
 }
}
