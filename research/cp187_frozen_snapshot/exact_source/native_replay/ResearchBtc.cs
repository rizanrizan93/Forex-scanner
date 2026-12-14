using Rizan.Portfolio;
using System.Text.Json;
static class ResearchBtc {
 public static Dictionary<DateTime,BtcSignal> Attach(Data data,Dictionary<DateTime,BtcSignal> primary,string output,bool export){
  var q=BtcCore.Aggregate(data.Rows.Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close)).ToList(),240);
  int before=primary.Count;EntryFamilies.MergeBtc(primary,q);
  if(Environment.GetEnvironmentVariable("RESEARCH_BTC_H4_COMPRESS32")=="1"){
   int prior=primary.Count;double atr=0;
   for(int i=0;i<q.Count;i++){
    var b=q[i];double pc=i>0?q[i-1].Close:b.Open;
    double tr=Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
    atr=i==0?tr:atr+(tr-atr)*(2d/15);
    if(i<32||b.Count!=240||!double.IsFinite(atr)||atr<=0)continue;
    DateTime at=b.At.AddHours(4);
    if(at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||(at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=22))continue;
    double hi=double.NegativeInfinity,lo=double.PositiveInfinity;
    for(int k=i-32;k<i;k++){hi=Math.Max(hi,q[k].High);lo=Math.Min(lo,q[k].Low);}
    if(hi-lo<4*atr&&b.Close>hi+.025*atr&&b.Close>b.Open)
      primary.TryAdd(at,new(at,1,atr,b.Close,EntryFamilies.BtcH4Compress32));
   }
   Console.WriteLine("BTC_H4_COMPRESS32_NONCOLLIDING="+(primary.Count-prior));
  }
  if(ResearchShadowRouter.Enabled){
   var added=primary.Values.Where(s=>s.Origin==EntryFamilies.BtcH4Compress32).ToList();
   var cs=added.Select(s=>new ResearchShadowRouter.Candidate(s.At,s.Origin,s.Side,s.Atr,2,8,4320)).ToList();
   var selected=ResearchShadowRouter.Select(data,cs,true).Select(s=>s.At).ToHashSet();
   foreach(var a in added)if(!selected.Contains(a.At))primary.Remove(a.At);
  }
  Console.WriteLine("NATIVE_SOURCE_BTC_TAPE primary="+before+" total="+primary.Count);
  return primary;
 }
 public static Dictionary<DateTime,BtcSignal> Compression(Data d){
  var rows=d.Rows.Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close)).ToList();
  var h=EntryFamilies.Features(BtcCore.Aggregate(rows,60));var q=EntryFamilies.Features(BtcCore.Aggregate(rows,240));
  var result=new Dictionary<DateTime,BtcSignal>();int j=-1;
  for(int i=100;i<h.Count;i++){
   var f=h[i];var b=f.Bar;var at=b.At.AddHours(1);while(j+1<q.Count&&q[j+1].Bar.At.AddHours(4)<=at)j++;
   if(at.Year<2019||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||j<100||!EntryFamilies.Complete(h,i,16,60))continue;
   var v=q[j];if(v.Bar.Count<192||at-v.Bar.At.AddHours(4)>TimeSpan.FromHours(4)||v.Bar.Close<=v.E80||v.E20<=v.E80||v.Efficiency<.2||!double.IsFinite(v.Efficiency))continue;
   double high=double.NegativeInfinity,range=0;
   for(int k=i-16;k<i;k++)high=Math.Max(high,h[k].Bar.High);
   for(int k=i-4;k<i;k++)range+=h[k].Bar.High-h[k].Bar.Low;
   if(f.Atr<=0||range/4>=h[i-1].Atr*.7||b.Close<=high+.1*f.Atr||b.Close<=b.Open||b.Close-b.Open>2.5*f.Atr||f.Rsi<45||f.Rsi>75)continue;
   result[at]=new(at,1,f.Atr,b.Close,EntryFamilies.BtcBullCompress);
  }
  return result;
 }
 public static Dictionary<DateTime,BtcSignal> MergeCompression(Dictionary<DateTime,BtcSignal> core,Dictionary<DateTime,BtcSignal> added){
  var r=new Dictionary<DateTime,BtcSignal>(core);foreach(var p in added)r.TryAdd(p.Key,p.Value);return r;
 }
}
