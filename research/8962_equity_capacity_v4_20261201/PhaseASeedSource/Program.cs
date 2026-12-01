using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;
using Rizan.Research.Seed;
static class Program{
 static DateTime D(string s)=>DateTime.Parse(s,CultureInfo.InvariantCulture,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal);
 static double F(string s)=>double.Parse(s,CultureInfo.InvariantCulture);
 sealed record Input(List<Bar>[] Bars,List<Reference> Open,List<Reference> Daily);
 static Input Read(string path,DateTime cutoff){
  int[] widths={15,60,240,1440};var a=widths.Select(_=>new List<Bar>()).ToArray();var openings=new List<Bar>();DateTime last=DateTime.MinValue;
  foreach(var row in File.ReadLines(path).Skip(1)){
   var p=row.Split(',');var t=D(p[0]);if(t>=cutoff)break;if(t<=last)throw new Exception("M1 order");last=t;
   double o=F(p[1]),h=F(p[2]),l=F(p[3]),c=F(p[4]);
   void Add(List<Bar> list,DateTime at,int width){
    if(list.Count==0||list[^1].At!=at)list.Add(new(at,o,h,l,c,1,width));
    else{var b=list[^1];list[^1]=b with{H=Math.Max(b.H,h),L=Math.Min(b.L,l),C=c,N=b.N+1};}
   }
   for(int j=0;j<widths.Length;j++){long ticks=TimeSpan.FromMinutes(widths[j]).Ticks;Add(a[j],new DateTime(t.Ticks-t.Ticks%ticks,DateTimeKind.Utc),widths[j]);}
   if(t.Hour>=6&&t.Hour<8)Add(openings,t.Date.AddHours(6),120);
  }
  foreach(var b in a)if(b.Count>0&&b[^1].Available>cutoff)b.RemoveAt(b.Count-1);
  return new(a,openings.Where(x=>x.N>=100&&x.Available<=cutoff).Select(x=>new Reference(x.Available,x.H,x.L)).ToList(),a[3].Where(x=>x.N>=600).Select(x=>new Reference(x.Available,x.H,x.L)).ToList());
 }
 static SeedRaw[] EntryOpen(string file,SeedRaw[] candidates,DateTime cutoff){
  var groups=candidates.OrderBy(x=>x.At).ThenBy(x=>x.Id).GroupBy(x=>x.At).Select(x=>(At:x.Key,Rows:x.ToArray())).ToArray();int i=0;var output=new List<SeedRaw>();
  foreach(var line in File.ReadLines(file).Skip(1)){
   var p=line.Split(',');var t=D(p[0]);if(t>=cutoff||i>=groups.Length)break;
   while(i<groups.Length&&groups[i].At<t)i++;
   if(i<groups.Length&&groups[i].At==t){double open=F(p[1]);output.AddRange(groups[i++].Rows.Where(x=>x.Side*(open-x.Anchor)>0));}
  }return output.ToArray();
 }
 static SeedRaw[] Build(string eur,string xau,DateTime cutoff){
   var e=Read(eur,cutoff);var x=Read(xau,cutoff);var start=D("2012-01-01");
   SeedRaw[] One(Input a,Input b,int s,string path)=>EntryOpen(path,RawFamilies.Open(a.Bars[0],a.Bars[1],a.Bars[2],a.Open,a.Daily,s,start,cutoff).Concat(RawFamilies.Cross(a.Bars[0],b.Bars[0],a.Bars[2],s,start,cutoff)).ToArray(),cutoff);
   return One(e,x,0,eur).Concat(One(x,e,1,xau)).OrderBy(z=>z.At).ThenBy(z=>z.Symbol).ThenBy(z=>z.Id).ToArray();
 }
 static void Main(string[] args){
   if(args.Length!=3)throw new ArgumentException("EUR.csv XAU.csv output.json");
   var cutoff=D("2019-01-01");var all=Build(args[0],args[1],cutoff);var counts=all.GroupBy(z=>z.Id).ToDictionary(g=>g.Key,g=>g.Count());
   var earlier=D("2016-01-01");var prefix=Build(args[0],args[1],earlier);
   if(!prefix.SequenceEqual(all.Where(x=>x.At<earlier)))throw new Exception("physical prefix mismatch");
   var expected=new Dictionary<int,int>{{10,237},{11,408},{12,161},{13,135},{14,103},{15,342},{16,99}};
   bool parity=expected.All(x=>counts.GetValueOrDefault(x.Key)==x.Value);
   File.WriteAllText(args[2],JsonSerializer.Serialize(new{Classification="RAW_CANDIDATES_ONLY_NO_HISTORICAL_ADMISSION",Counts=counts,Expected=expected,CountParity=parity,PhysicalPrefix=true,Rows=all}));
   Console.WriteLine(JsonSerializer.Serialize(new{counts,expected,parity,physicalPrefix=true}));
   if(!parity)throw new Exception("raw count mismatch; reject promotion");
 }
}
