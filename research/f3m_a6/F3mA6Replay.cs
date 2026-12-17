using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;

// Historical qualification driver. Uses independently regenerated RAW candidates,
// not archived admitted seed tape as a decision source. No broker order authority.
internal static class F3mA6Replay {
 sealed record Raw(long Minute,int Index,int Symbol,int Side,int Trend,double Atr,double Anchor);
 sealed record Geometry(int Risk,int Sl,int Tp,int Hold);
 static DateTime Time(long minute)=>DateTime.UnixEpoch.AddMinutes(minute);
 static double F(string x)=>double.Parse(x,CultureInfo.InvariantCulture);
 static Raw[] ReadRaw(string path,int symbol){
  using var b=new BinaryReader(File.OpenRead(path));
  if(b.BaseStream.Length%40!=0)throw new Exception("A6_RAW_WIDTH");
  var rows=new List<Raw>();
  while(b.BaseStream.Position<b.BaseStream.Length){
   var r=new Raw(b.ReadInt64(),b.ReadInt32(),b.ReadInt32(),b.ReadInt32(),b.ReadInt32(),b.ReadDouble(),b.ReadDouble());
   if(r.Symbol!=symbol||r.Side is not (1 or -1)||r.Trend>>8<=0||!double.IsFinite(r.Atr)||r.Atr<=0||!double.IsFinite(r.Anchor)||r.Anchor<=0||
      (rows.Count>0&&(r.Minute<rows[^1].Minute||(r.Minute==rows[^1].Minute&&r.Trend<rows[^1].Trend))))throw new Exception("A6_RAW_ORDER");
   rows.Add(r);
  }
  return rows.ToArray();
 }
 static Dictionary<int,JsonElement> Modules(string path){
  using var d=JsonDocument.Parse(File.ReadAllText(path));
  return d.RootElement[0].GetProperty("Seed").GetProperty("Modules").EnumerateArray().ToDictionary(x=>x.GetProperty("Id").GetInt32(),x=>x.Clone());
 }
 static void Emit(BinaryWriter w,Raw r,int encoded){
  w.Write(r.Minute);w.Write(r.Index);w.Write(r.Symbol);w.Write(r.Side);w.Write((encoded<<8)|(r.Trend&255));w.Write(r.Atr);w.Write(r.Anchor);
 }
 internal static void Run(string[] args){
  if(args.Length!=8)throw new ArgumentException("usage --f3m-a6-seed-parity symbol prices.csv raw.bin source15_profile.json cp117_profile.json expected.bin output.bin");
  int sid=int.Parse(args[1],CultureInfo.InvariantCulture);
  var raw=ReadRaw(args[3],sid);
  var orig=Modules(args[4]);var bank=Modules(args[5]);
  var geom=orig.ToDictionary(x=>x.Key,x=>{
   var b=bank[1000+10*x.Key];
   return new Geometry(x.Value.GetProperty("Risk").GetInt32(),b.GetProperty("Sl").GetInt32(),b.GetProperty("Tp").GetInt32(),b.GetProperty("Hold").GetInt32());
  });
  var book=new F3mSeedTrialBook(sid);
  int i=0,keep=0,veto=0,settled=0;long bars=0,processed=0;
  DateTime last=default;
  using(var w=new BinaryWriter(new FileStream(args[7],FileMode.CreateNew,FileAccess.Write))){
   using var reader=new StreamReader(args[2]);
   string header=reader.ReadLine()??throw new Exception("A6_EMPTY_PRICE");
   if(sid==0?header!="timestamp,open,high,low,close":!header.StartsWith("timestamp,open,high,low,close,spread,"))throw new Exception("A6_PRICE_SCHEMA");
   string? line;
   while((line=reader.ReadLine())!=null){
    var at=DateTimeOffset.ParseExact(line.AsSpan(0,25),"yyyy-MM-dd HH:mm:sszzz",CultureInfo.InvariantCulture,DateTimeStyles.None).UtcDateTime;
    if(at<=last)throw new Exception("A6_PRICE_ORDER");last=at;bars++;
    if(i<raw.Length&&Time(raw[i].Minute)<at)throw new Exception("A6_MISSING_CANDIDATE_BAR");
    if(book.Pending==0&&(i==raw.Length||Time(raw[i].Minute)!=at))continue;
    var p=line.Split(',');double o=F(p[1]),h=F(p[2]),l=F(p[3]),sp=sid==0?.00001:F(p[5]);
    book.Open(at,o,sp);
    while(i<raw.Length&&Time(raw[i].Minute)==at){
     var r=raw[i++];int family=r.Trend>>8;var g=geom[family];
     var d=book.Candidate(family,g.Risk,r.Side,r.Atr,r.Anchor,g.Sl,g.Tp,g.Hold);
     if(d.Keep){Emit(w,r,d.EncodedId);keep++;}else veto++;
    }
    settled+=book.Close(new(at,o,h,l,sp),at.AddMinutes(1));processed++;
   }
  }
  if(i!=raw.Length)throw new Exception("A6_MISSING_CANDIDATES");
  var expected=File.ReadAllBytes(args[6]);var actual=File.ReadAllBytes(args[7]);
  bool exact=expected.AsSpan().SequenceEqual(actual);
  Console.WriteLine(JsonSerializer.Serialize(new{symbol=sid,raw=i,admitted=keep,vetoed=veto,settled,pending=book.Pending,bars,processed,expectedRows=expected.Length/40,exact,classification="HISTORICAL_CANDIDATE_TO_STREAMING_SEED_PARITY"}));
  if(!exact)throw new Exception("A6_FROZEN_SEED_MISMATCH");
 }
 internal static void RunFamily1(string[] args){
  if(args.Length!=4)throw new ArgumentException("usage --f3m-a6-family1 xau.csv expected_source15.bin output.tsv");
  var expected=ReadRaw(args[2],1).Where(x=>(x.Trend>>8)==1).ToArray();
  var generator=new F3mFamily1();
  var actual=new List<F3mFamily1.Signal>();long bars=0;
  using(var reader=new StreamReader(args[1])){
   if(!(reader.ReadLine()??"").StartsWith("timestamp,open,high,low,close,spread,"))throw new Exception("A6B_PRICE_SCHEMA");
   string? line;
   while((line=reader.ReadLine())!=null){
    var at=DateTimeOffset.ParseExact(line.AsSpan(0,25),"yyyy-MM-dd HH:mm:sszzz",CultureInfo.InvariantCulture,DateTimeStyles.None).UtcDateTime;
    var s=generator.Open(at);if(s.HasValue)actual.Add(s.Value);
    var p=line.Split(',');generator.Close(at,F(p[1]),F(p[2]),F(p[3]),F(p[4]),at.AddMinutes(1));bars++;
   }
  }
  using(var w=new StreamWriter(new FileStream(args[3],FileMode.CreateNew,FileAccess.Write))){
   foreach(var s in actual)w.WriteLine(string.Join("\t",s.At.ToString("O"),s.Side,s.Atr.ToString("R",CultureInfo.InvariantCulture),s.Anchor.ToString("R",CultureInfo.InvariantCulture)));
  }
  bool keys=actual.Count==expected.Length;double atrError=0,anchorError=0;int common=0;
  var map=expected.ToDictionary(x=>Time(x.Minute));
  foreach(var s in actual){
   if(!map.TryGetValue(s.At,out var r)||s.Side!=r.Side){keys=false;continue;}
   common++;atrError=Math.Max(atrError,Math.Abs(s.Atr-r.Atr));anchorError=Math.Max(anchorError,Math.Abs(s.Anchor-r.Anchor));
  }
  bool pass=keys&&common==expected.Length&&atrError<=1e-10&&anchorError<=1e-10;
  Console.WriteLine(JsonSerializer.Serialize(new{bars,actual=actual.Count,expected=expected.Length,common,keys,atrError,anchorError,tolerance=1e-10,pass,classification="ACTUAL_RAW_PRICE_TO_NATIVE_STREAMING_FAMILY1"}));
  if(!pass)throw new Exception("A6B_FAMILY1_MISMATCH");
 }
}
