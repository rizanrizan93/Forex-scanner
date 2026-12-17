using System;
using System.Collections.Generic;
using System.Linq;

// Research candidate for SOURCE15 families 2,3,4,6,7,8,9,10-16.
// Pinned CP17 raw_legacy/asia9 and frozen 10512 OPEN/CROSS rules.
// All inputs are closed UTC M1 plus next-minute open. Not broker execution.
internal sealed class F3mSource15 {
 internal readonly record struct Minute(DateTime At,double O,double H,double L,double C,double Spread);
 internal readonly record struct Signal(DateTime At,int Symbol,int Family,int Side,double Atr,double Anchor);
 sealed class Bar {
  internal DateTime End;
  internal double O,H,L,C,Atr,E20,E80;
  internal int Count,Index;
  internal Bar(DateTime end,Minute m){End=end;O=m.O;H=m.H;L=m.L;C=m.C;Count=1;}
  internal void Add(Minute m){H=Math.Max(H,m.H);L=Math.Min(L,m.L);C=m.C;Count++;}
 }
 sealed class Frame {
  internal readonly int Tf;
  internal readonly List<Bar> History=new();
  internal Bar? Pending;
  internal Bar? Last=>History.Count==0?null:History[^1];
  internal int Count;
  internal Frame(int tf){Tf=tf;}
  static double Ew(double prev,double x,double a)=>prev==x?prev:(1-a)*prev+a*x;
  internal void Push(Minute m){
   long ticks=Tf*TimeSpan.TicksPerMinute;
   var end=new DateTime(m.At.Ticks/ticks*ticks+ticks,DateTimeKind.Utc);
   if(Pending==null)Pending=new Bar(end,m);
   else if(Pending.End==end)Pending.Add(m);
   else throw new InvalidOperationException("A6C_UNSEALED_FRAME");
  }
  internal Bar? Seal(DateTime at){
   if(Pending==null||Pending.End>at)return null;
   var b=Pending;Pending=null;var p=Last;
   var pc=p?.C??b.O;
   double tr=Math.Max(b.H-b.L,Math.Max(Math.Abs(b.H-pc),Math.Abs(b.L-pc)));
   b.Atr=p==null?tr:Ew(p.Atr,tr,1d/14);
   b.E20=p==null?b.C:Ew(p.E20,b.C,2d/21);
   b.E80=p==null?b.C:Ew(p.E80,b.C,2d/81);
   b.Index=Count++;History.Add(b);
   if(History.Count>100)History.RemoveAt(0);
   return b;
  }
  internal Bar? Prior(int n)=>History.Count>n?History[History.Count-1-n]:null;
  internal Bar? At(DateTime end)=>History.LastOrDefault(b=>b.End==end);
  internal double Extreme(int n,bool high){
   if(History.Count<=n)return double.NaN;
   double result=high?double.NegativeInfinity:double.PositiveInfinity;
   for(int i=1;i<=n;i++){var b=Prior(i)!;result=high?Math.Max(result,b.H):Math.Min(result,b.L);}
   return result;
  }
  internal double MedianAtr(int n,int min){
   var xs=History.Take(History.Count-1).TakeLast(n).Select(b=>b.Atr).OrderBy(v=>v).ToArray();
   if(xs.Length<min)return double.NaN;
   return xs.Length%2==1?xs[xs.Length/2]:(xs[xs.Length/2-1]+xs[xs.Length/2])/2;
  }
  internal double Efficiency(){
   if(History.Count<21)return double.NaN;
   double sum=0;for(int i=0;i<20;i++)sum+=Math.Abs(Prior(i)!.C-Prior(i+1)!.C);
   return Math.Abs(Prior(0)!.C-Prior(20)!.C)/sum;
  }
 }
 sealed class Reference {
  internal DateTime Day,Available;
  internal double H=double.NegativeInfinity,L=double.PositiveInfinity;
  internal int N;
  internal Reference(DateTime day,DateTime available){Day=day;Available=available;}
  internal void Add(Minute m){N++;H=Math.Max(H,m.H);L=Math.Min(L,m.L);}
 }
 sealed class Ranges {
  readonly int from,to,min;
  Reference? active;
  readonly List<Reference> closed=new();
  internal Ranges(int from,int to,int min){this.from=from;this.to=to;this.min=min;}
  internal void Seal(DateTime at){
   if(active==null||active.Available>at)return;
   if(active.N>=min){closed.Add(active);if(closed.Count>8)closed.RemoveAt(0);}
   active=null;
  }
  internal void Add(Minute m){
   if(m.At.Hour<from||m.At.Hour>=to)return;
   if(active==null)active=new Reference(m.At.Date,m.At.Date.AddHours(to));
   if(active.Day!=m.At.Date)throw new InvalidOperationException("A6C_RANGE_CLOCK");
   active.Add(m);
  }
  internal Reference? At(DateTime at)=>closed.LastOrDefault(x=>x.Available<=at);
 }
 sealed class BreakState {
  double value=double.NaN;
  int remaining;
  internal double Prior()=>remaining>0?value:double.NaN;
  internal void Advance(bool hit,double edge){if(hit){value=edge;remaining=4;} /* shift(1) then ffill(limit=3) */ else if(remaining>0)remaining--;}
 }
 sealed class CrossState {
  readonly List<(double Own,double Peer)> closes=new(),returns=new();
  internal (double Z,double Corr,double PeerRet) Update(double own,double peer){
   double x=closes.Count>=8?Math.Log(own/closes[^8].Own):double.NaN;
   double y=closes.Count>=8?Math.Log(peer/closes[^8].Peer):double.NaN;
   var a=returns.Where(r=>double.IsFinite(r.Own)).Select(r=>r.Own).ToArray();
   var b=returns.Where(r=>double.IsFinite(r.Peer)).Select(r=>r.Peer).ToArray();
   var p=returns.Where(r=>double.IsFinite(r.Own)&&double.IsFinite(r.Peer)).ToArray();
   static double Sd(double[] q){if(q.Length<60)return double.NaN;double m=q.Average();return Math.Sqrt(q.Sum(v=>(v-m)*(v-m))/(q.Length-1));}
   double corr=double.NaN;
   if(p.Length>=60){
    double am=p.Average(r=>r.Own),bm=p.Average(r=>r.Peer),xx=0,yy=0,xy=0;
    foreach(var r in p){double dx=r.Own-am,dy=r.Peer-bm;xx+=dx*dx;yy+=dy*dy;xy+=dx*dy;}
    corr=xy/Math.Sqrt(xx*yy);
   }
   double z=x/Sd(a)-y/Sd(b);
   closes.Add((own,peer));if(closes.Count>8)closes.RemoveAt(0);
   returns.Add((x,y));if(returns.Count>80)returns.RemoveAt(0);
   return(z,corr,y);
  }
 }
 sealed class Symbol {
  internal readonly int Id;
  internal readonly Dictionary<int,Frame> Frames=new();
  internal readonly Dictionary<int,Bar> Just=new();
  internal readonly Ranges Asia=new(0,6,300),Opening=new(6,8,100),Daily=new(0,24,600);
  internal readonly BreakState Legacy4=new(),Asia9=new();
  internal readonly CrossState Cross=new();
  internal Symbol(int id){Id=id;foreach(int tf in new[]{10,15,30,60,120,240})Frames.Add(tf,new Frame(tf));}
  internal void Seal(DateTime at){
   Asia.Seal(at);Opening.Seal(at);Daily.Seal(at);
   Just.Clear();foreach(var f in Frames){var b=f.Value.Seal(at);if(b!=null)Just.Add(f.Key,b);}
  }
  internal void Close(Minute m){Asia.Add(m);Opening.Add(m);Daily.Add(m);foreach(var f in Frames.Values)f.Push(m);}
 }
 readonly Symbol[] symbols={new Symbol(0),new Symbol(1)};
 readonly F3mFamily1 family1=new();
 DateTime last;
 static bool Finite(double x)=>double.IsFinite(x);
 static bool Session(DateTime at,int start,int end)=>at.Year>=2012&&at.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday)&&at.Hour>=start&&at.Hour<end;
 static double Cp(Bar b)=>(b.C-b.L)/(b.H-b.L);
 static bool Valid(Minute m)=>m.At.Kind==DateTimeKind.Utc&&m.At.Ticks%TimeSpan.TicksPerMinute==0&&Finite(m.O)&&Finite(m.H)&&Finite(m.L)&&Finite(m.C)&&m.L>0&&m.H>=Math.Max(m.O,m.C)&&m.L<=Math.Min(m.O,m.C)&&Finite(m.Spread)&&m.Spread>=0;
 static bool Higher(Symbol s,Bar b,out double strength,out double vol,out double openVol,out double eff){
  var f=s.Frames[240];var h=f.Last;strength=vol=openVol=eff=double.NaN;
  if(h==null||h.End>b.End||b.End-h.End>TimeSpan.FromMinutes(480)||h.Index<80||h.Count!=240||h.Atr<=0)return false;
  strength=(h.E20-h.E80)/h.Atr;vol=h.Atr/f.MedianAtr(60,40);openVol=h.Atr/f.MedianAtr(80,60);eff=f.Efficiency();
  return Finite(strength);
 }
 static bool Filter(int sid,int family,int side,double atr,double anchor,Minute entry){
  if(family!=7&&family!=8)return true;
  if(side*(entry.O-anchor)<=0)return false;
  double sp=sid==0?.00001:entry.Spread,tp=family==7?5:8,hold=family==7?240:480;
  foreach(int co in new[]{1,2}){
   double slip=(sid==0?.00001:.05)*co,fee=(sid==0?.00003:.03)*co;
   double e=entry.O+(side>0?sp:0)+side*slip,an=anchor+(side<0?sp:0);
   double dist=Math.Max(Math.Max(1.25*atr,side*(e-an)),sid==0?.00005:.5);
   double fund=(sid==0?.00002:.00005)*co,per=dist+2*fee+slip+e*fund*hold/1440;
   if((tp*dist-2*fee-slip)/per<.8)return false;
  }
  return true;
 }
 static void Legacy(Symbol s,int id,int tf,int side,int lb,double comp,double lim,string kind,bool trend,Minute? entry,List<Signal> output){
  if(!s.Just.TryGetValue(tf,out var b))return;
  var f=s.Frames[tf];double hi=f.Extreme(lb,true),lo=f.Extreme(lb,false),a=b.Atr,body=b.C-b.O,cp=Cp(b),edge=side==1?hi:lo;
  bool br=side*(b.C-edge)>.05*a&&side*body>lim*a&&(f.Prior(1)?.Atr??double.NaN)<comp*f.MedianAtr(60,50);
  bool sweep=(side==1?b.L<lo&&b.C>lo&&cp>.7:b.H>hi&&b.C<hi&&cp<.3)&&side*body>0;
  bool test=kind=="break"?br:sweep;
  if(kind=="retest"){
   double prev=s.Legacy4.Prior();
   test=(side==1?b.L<=prev+.15*a:b.H>=prev-.15*a)&&side*(b.C-prev)>.05*a&&side*body>0&&(tf==10||(side==1?cp>.6:cp<.4));
   s.Legacy4.Advance(br,edge);
  }
  if(!entry.HasValue||entry.Value.At!=b.End||b.Count!=tf||b.Index<160||a<=0||!Session(b.End,tf==10?7:6,tf==10?16:18)||!test||!Higher(s,b,out double st,out double v,out _,out _)||!Finite(v))return;
  bool gate=trend?side*st>.7&&v<1.7:Math.Abs(st)<.7&&v<1.4;
  double anchor=side==1?b.L-.03*a:b.H+.03*a;
  if(gate&&Filter(s.Id,id,side,a,anchor,entry.Value))output.Add(new(b.End,s.Id,id,side,a,anchor));
 }
 static void Asia(Symbol s,Minute? entry,List<Signal> output){
  if(!s.Just.TryGetValue(15,out var b))return;
  var reference=s.Asia.At(b.End);double edge=reference?.H??double.NaN,a=b.Atr,body=b.C-b.O,cp=Cp(b);
  double prev=s.Asia9.Prior();
  bool br=b.C-edge>.05*a&&(s.Frames[15].Prior(1)?.C??double.NaN)-edge<=0&&body>.4*a&&cp>.65;
  bool ret=b.L-prev<.15*a&&b.C-prev>.02*a&&body>.1*a&&cp>.6&&prev==edge;
  s.Asia9.Advance(br,edge);
  if(entry.HasValue&&entry.Value.At==b.End&&b.Count==15&&a>0&&Session(b.End,7,17)&&reference!=null&&reference.Available.Date==b.End.Date&&b.End-reference.Available<=TimeSpan.FromHours(11)&&ret&&Higher(s,b,out double st,out _,out _,out _)&&Math.Abs(st)<.9)
   output.Add(new(b.End,s.Id,9,1,a,b.L-.05*a));
 }
 static void OpenFamily(Symbol s,int id,int tf,bool priorDay,bool failed,bool lowVol,Minute? entry,List<Signal> output){
  if(!s.Just.TryGetValue(tf,out var b)||!entry.HasValue||entry.Value.At!=b.End||b.Count!=tf||b.Atr<=0||!Session(b.End,8,17))return;
  var reference=(priorDay?s.Daily:s.Opening).At(b.End);
  if(reference==null||b.End-reference.Available>TimeSpan.FromHours(priorDay?72:9)||(!priorDay&&reference.Available.Date!=b.End.Date))return;
  if(!Higher(s,b,out double st,out _,out double vr,out double ef)||!Finite(vr)||!Finite(ef))return;
  bool gate=Math.Abs(st)<1.2&&vr<(lowVol?1.0:1.5)&&ef<(lowVol?.4:.45);
  double a=b.Atr,body=b.C-b.O,cp=1-Cp(b),edge=reference.H,anchor=b.H+.05*a;
  bool direct=-(b.H-edge)<-.04*a&&-(b.C-edge)>.04*a&&-body>.08*a&&cp>.65;
  bool fail=-((s.Frames[tf].Prior(1)?.C??double.NaN)-edge)<-.05*a&&-(b.C-edge)>.05*a&&-body>.35*a&&cp>.65;
  if(gate&&(failed?fail:direct)&&-(entry.Value.O-anchor)>0)output.Add(new(b.End,s.Id,id,-1,a,anchor));
 }
 static void Cross(Symbol s,Symbol peer,Minute? entry,List<Signal> output){
  if(!s.Just.TryGetValue(15,out var b))return;
  var ob=peer.Frames[15].At(b.End);var f=s.Frames[15];
  var stats=s.Cross.Update(b.C,ob?.C??double.NaN);
  if(!entry.HasValue||entry.Value.At!=b.End||b.Count!=15||ob?.Count!=15||b.Atr<=0||!Session(b.End,6,17)||!Higher(s,b,out double st,out double vr,out _,out double ef)||!Finite(vr)||!Finite(ef)||!Finite(stats.Z)||!(stats.Corr>.2))return;
  void Test(int id,int side,bool reclaim){
   double a=b.Atr,body=b.C-b.O,pos=side==1?Cp(b):1-Cp(b);
   double edge=f.Extreme(12,side<0),ext=side==1?b.L:b.H;
   bool wick=side*(ext-edge)<0&&side*(b.C-edge)>0&&pos>.65&&side*body>0;
   var prev=f.Prior(1);
   bool rec=prev!=null&&side*(b.C-b.E20)>0&&side*(prev.C-prev.E20)<0&&pos>.65&&side*body>.15*a;
   bool div=side*stats.Z< -1&&side*stats.PeerRet>0;
   bool gate=reclaim?vr<1&&Math.Abs(st)<2:Math.Abs(st)<1.2&&vr<1.3&&ef<.45;
   double anchor=side==1?b.L-.05*a:b.H+.05*a;
   if(gate&&div&&(reclaim?rec:wick)&&side*(entry.Value.O-anchor)>0)output.Add(new(b.End,s.Id,id,side,a,anchor));
  }
  if(s.Id==1)Test(12,-1,true);else{Test(13,1,true);Test(14,-1,false);}
 }
 // Explicit open/close interface. Timely historical events only. A live host must
 // establish a certified multi-symbol watermark and handle delayed/missing feed separately.
 internal readonly record struct Quote(DateTime At,double Bid,double Spread);
 Quote? pendingEur,pendingXau;
 DateTime pendingAt;
 static bool ValidQuote(Quote q)=>q.At.Kind==DateTimeKind.Utc&&q.At.Ticks%TimeSpan.TicksPerMinute==0&&Finite(q.Bid)&&q.Bid>0&&Finite(q.Spread)&&q.Spread>=0;
 static Minute? Placeholder(Quote? q)=>q.HasValue?new Minute(q.Value.At,q.Value.Bid,q.Value.Bid,q.Value.Bid,q.Value.Bid,q.Value.Spread):null;
 internal Signal[] Open(Quote? eurQuote,Quote? xauQuote){
  if(pendingAt!=default||(!eurQuote.HasValue&&!xauQuote.HasValue))throw new ArgumentException("A6D_OPEN_STATE");
  DateTime at=(eurQuote??xauQuote)!.Value.At;
  if(at<=last||(eurQuote.HasValue&&(!ValidQuote(eurQuote.Value)||eurQuote.Value.At!=at))||(xauQuote.HasValue&&(!ValidQuote(xauQuote.Value)||xauQuote.Value.At!=at)))throw new ArgumentException("A6D_OPEN_CLOCK");
  pendingAt=at;pendingEur=eurQuote;pendingXau=xauQuote;
  Minute? eur=Placeholder(eurQuote),xau=Placeholder(xauQuote);
  var output=new List<Signal>();
  foreach(var s in symbols)s.Seal(at);
  var e=symbols[0];var x=symbols[1];
  Legacy(e,2,60,1,8,0,0,"sweep",true,eur,output);
  Legacy(e,3,120,1,32,.85,.35,"break",true,eur,output);
  Legacy(e,6,10,1,12,.85,.65,"sweep",false,eur,output);
  Legacy(e,7,10,-1,12,.85,.65,"sweep",false,eur,output);
  Legacy(x,4,30,-1,32,.85,.35,"retest",true,xau,output);
  Legacy(x,8,10,-1,12,.85,.65,"sweep",true,xau,output);
  Asia(e,eur,output);
  OpenFamily(x,10,15,false,true,true,xau,output);
  OpenFamily(x,11,15,false,false,true,xau,output);
  OpenFamily(e,15,15,false,true,false,eur,output);
  OpenFamily(e,16,60,true,false,true,eur,output);
  Cross(e,x,eur,output);Cross(x,e,xau,output);
  if(xauQuote.HasValue){
   var f=family1.Open(at);
   if(f.HasValue)output.Add(new(at,1,1,f.Value.Side,f.Value.Atr,f.Value.Anchor));
  }
  return output.OrderBy(q=>q.Symbol).ThenBy(q=>q.Family).ToArray();
 }
 static bool Match(Quote? q,Minute? m)=>q.HasValue==m.HasValue&&(!q.HasValue||(Valid(m!.Value)&&q.Value.At==m.Value.At&&q.Value.Bid==m.Value.O&&q.Value.Spread==m.Value.Spread));
 internal void Close(Minute? eur,Minute? xau,DateTime observed){
  if(pendingAt==default||observed.Kind!=DateTimeKind.Utc||observed!=pendingAt.AddMinutes(1)||!Match(pendingEur,eur)||!Match(pendingXau,xau))throw new ArgumentException("A6D_CLOSE_UNCERTIFIED_OR_MISMATCH");
  if(xau.HasValue){var v=xau.Value;family1.Close(pendingAt,v.O,v.H,v.L,v.C,observed);symbols[1].Close(v);}
  if(eur.HasValue)symbols[0].Close(eur.Value);
  last=pendingAt;pendingAt=default;pendingEur=pendingXau=null;
 }
 internal Signal[] Step(Minute? eur,Minute? xau){
  if((eur.HasValue&&!Valid(eur.Value))||(xau.HasValue&&!Valid(xau.Value)))throw new ArgumentException("A6C_M1_GEOMETRY");
  Quote? e=eur.HasValue?new Quote(eur.Value.At,eur.Value.O,eur.Value.Spread):null;
  Quote? x=xau.HasValue?new Quote(xau.Value.At,xau.Value.O,xau.Value.Spread):null;
  var signals=Open(e,x);Close(eur,xau,(e??x)!.Value.At.AddMinutes(1));return signals;
 }
}
