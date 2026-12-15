using System.Text.Json;
using Rizan.Portfolio;
using X=Rizan.Portfolio.Xau;

// Market-driver tape adapter only. Trade calculations use linked production source.
static class ResearchXau {
 static HashSet<DateTime> added=new(), original=new();
 static Dictionary<DateTime,int> directions=new();
 static Dictionary<DateTime,string> origins=new();
 public static bool IsAdded(DateTime at)=>added.Contains(at);
 public static bool IsOriginal(DateTime at)=>original.Contains(at);
 public static X.FrozenContract Contract(X.FrozenContract c,DateTime at)=>EntryFamilies.XauContract(c,origins.GetValueOrDefault(at,EntryFamilies.Incumbent),directions.GetValueOrDefault(at));
 public static Tape Attach(Tape primary,Tape extra,string path){
  original=new(primary.Signals.Keys);var combined=new Dictionary<DateTime,SignalPoint>(primary.Signals);
  foreach(var p in extra.Signals)if(!combined.ContainsKey(p.Key)){
   var s=(X.Signal)p.Value.Signal; if(!EntryFamilies.IsAddedXau(s.Origin))throw new Exception("INVALID_RESEARCH_XAU_ORIGIN");
   combined[p.Key]=new(s,p.Value.Fast,p.Value.Slow);added.Add(p.Key);directions[p.Key]=s.Side;origins[p.Key]=s.Origin;
  }
  return new(combined,primary.Confirmations);
 }
 public static Tape Generate(Data data){
  var h=BtcCore.Aggregate(data.Rows.Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close)).ToList(),60);
  var f=EntryFamilies.Features(h);var sig=new Dictionary<DateTime,SignalPoint>();
  for(int i=100;i<f.Count;i++){var at=f[i].Bar.At.AddHours(1);var s=EntryFamilies.XauEvaluate(f,i,at);if(s!=null)sig[at]=new(s);}
  bool h2=Environment.GetEnvironmentVariable("RESEARCH_XAU_H2_COMPRESS32")=="1", h4=Environment.GetEnvironmentVariable("RESEARCH_XAU_H4_SWEEP16")=="1";
  bool htrend=Environment.GetEnvironmentVariable("RESEARCH_XAU_H4_TREND24")=="1";
  if(h2||h4||htrend){
   var candidates=new List<ResearchShadowRouter.Candidate>();
   var raw=data.Rows.Where(r=>r.At>=new DateTime(2018,1,1,0,0,0,DateTimeKind.Utc)).Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close)).ToList();
   var days=BtcCore.Aggregate(raw,1440);double e20=0,e80=0;var trends=new int[days.Count];
   for(int i=0;i<days.Count;i++){e20=i==0?days[i].Close:e20+(days[i].Close-e20)*2/21;e80=i==0?days[i].Close:e80+(days[i].Close-e80)*2/81;trends[i]=i>=79?Math.Sign(e20-e80):0;}
   void Add(int tf,int look,bool sweep,string origin){
    var bars=BtcCore.Aggregate(raw,tf);int j=-1,rawCount=0,addedCount=0;double atr=0;
    for(int i=0;i<bars.Count;i++){
     var b=bars[i];double pc=i>0?bars[i-1].Close:b.Open;double tr=Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
     atr=i==0?tr:atr+(tr-atr)*2/15;var at=b.At.AddMinutes(tf);
     while(j+1<days.Count&&days[j+1].At.AddDays(1)<=at)j++;
     if(i<look||at.Year<2019||b.Count!=tf||!double.IsFinite(atr)||atr<=0||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||(at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=20))continue;
     double hi=double.NegativeInfinity,lo=double.PositiveInfinity;
     for(int k=i-look;k<i;k++){hi=Math.Max(hi,bars[k].High);lo=Math.Min(lo,bars[k].Low);}
     bool ok=sweep?j>=0&&trends[j]>0&&b.Low<lo-.05*atr&&b.Close>lo+.05*atr&&b.Close>b.Open:(hi-lo)<4*atr&&b.Close>hi+.025*atr&&b.Close>b.Open;
     if(!ok)continue;rawCount++;
     candidates.Add(new(at,origin,1,atr,sweep?2:1.5,sweep?6:4,sweep?2880:1440));addedCount++;
    }
    Console.WriteLine(origin+" RAW="+rawCount+" NONCOLLIDING_ADDED="+addedCount);
   }
   if(h2)Add(120,32,false,EntryFamilies.XauH2Compress32);
   if(h4)Add(240,16,true,EntryFamilies.XauH4Sweep16);
   if(htrend){
    var bars=BtcCore.Aggregate(raw,240);double atr=0,f12=0,s48=0;int j=-1,n=0;
    for(int i=0;i<bars.Count;i++){
     var b=bars[i];double pc=i>0?bars[i-1].Close:b.Open;double tr=Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
     atr=i==0?tr:atr+(tr-atr)*2/15;f12=i==0?b.Close:f12+(b.Close-f12)*2/13;s48=i==0?b.Close:s48+(b.Close-s48)*2/49;
     var at=b.At.AddHours(4);while(j+1<days.Count&&days[j+1].At.AddDays(1)<=at)j++;
     if(i<48||j<79||trends[j]<=0||f12<=s48||b.Count<180||at.Year<2019||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||(at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=20))continue;
     double hi=double.NegativeInfinity;for(int k=i-24;k<i;k++)hi=Math.Max(hi,bars[k].High);
     if(atr>0&&b.Close>hi+.025*atr&&b.Close>b.Open){candidates.Add(new(at,EntryFamilies.XauH4Trend24,1,atr,1.5,4,4320));n++;}
    }
    Console.WriteLine("XAU_H4_TREND24_D1 RAW="+n);
   }
   var selected=ResearchShadowRouter.Select(data,candidates,false);int added=0;
   foreach(var z in selected){
    int i=data.Lower(z.At);if(i>=data.Rows.Length||data.Rows[i].At!=z.At)continue;
    double reference=data.Rows[i-1].Close;
    if(sig.TryAdd(z.At,new(new X.Signal(z.At,z.Side,0,z.Atr,reference,z.Origin))))added++;
   }
   Console.WriteLine("XAU_SWING_NATIVE_NONCOLLIDING="+added);
  }
  return new(sig,new());
 }
 public static void Handoff(DateTime at,DateTime entry){}
}
