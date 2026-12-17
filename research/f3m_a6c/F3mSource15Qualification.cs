using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;

internal static class F3mSource15Qualification {
 static double F(string s)=>double.Parse(s,CultureInfo.InvariantCulture);
 sealed class Reader:IDisposable{
  readonly StreamReader r;readonly int sid;DateTime last;
  internal F3mSource15.Minute? Current;
  internal long Count;
  internal Reader(string path,int sid){this.sid=sid;r=new(path);var h=r.ReadLine()??"";if(sid==0?h!="timestamp,open,high,low,close":!h.StartsWith("timestamp,open,high,low,close,spread,"))throw new Exception("A6C_SCHEMA");Next();}
  internal void Next(){
   var line=r.ReadLine();if(line==null){Current=null;return;}
   var at=DateTimeOffset.ParseExact(line.AsSpan(0,25),"yyyy-MM-dd HH:mm:sszzz",CultureInfo.InvariantCulture,DateTimeStyles.None).UtcDateTime;
   if(at<=last)throw new Exception("A6C_PRICE_ORDER");last=at;
   var p=line.Split(',');Current=new(at,F(p[1]),F(p[2]),F(p[3]),F(p[4]),sid==0?.00001:F(p[5]));Count++;
  }
  public void Dispose()=>r.Dispose();
 }
 static void Emit(BinaryWriter w,F3mSource15.Signal s){
  w.Write((s.At-DateTime.UnixEpoch).Ticks/TimeSpan.TicksPerMinute);w.Write(0);w.Write(s.Symbol);w.Write(s.Side);w.Write(1+(s.Family<<8));w.Write(s.Atr);w.Write(s.Anchor);
 }
 sealed record Raw(long Minute,int Index,int Symbol,int Side,int Trend,double Atr,double Anchor);
 static Raw[] Read(string path){
  using var r=new BinaryReader(File.OpenRead(path));if(r.BaseStream.Length%40!=0)throw new Exception("A6C_RAW_WIDTH");
  var list=new List<Raw>();while(r.BaseStream.Position<r.BaseStream.Length)list.Add(new(r.ReadInt64(),r.ReadInt32(),r.ReadInt32(),r.ReadInt32(),r.ReadInt32(),r.ReadDouble(),r.ReadDouble()));return list.ToArray();
 }
 internal static void Run(string[] args){
  bool generateOnly=args.Length==5;
  if(!generateOnly&&args.Length!=7)throw new ArgumentException("usage --f3m-a6c-source15 eur.csv xau.csv [expected_eur.bin expected_xau.bin] output_eur.bin output_xau.bin");
  int outputIndex=generateOnly?3:5;
  var g=new F3mSource15();using var e=new Reader(args[1],0);using var x=new Reader(args[2],1);
  using(var ew=new BinaryWriter(new FileStream(args[outputIndex],FileMode.CreateNew,FileAccess.Write)))
  using(var xw=new BinaryWriter(new FileStream(args[outputIndex+1],FileMode.CreateNew,FileAccess.Write))){
   while(e.Current.HasValue||x.Current.HasValue){
    var at=e.Current.HasValue&&(!x.Current.HasValue||e.Current.Value.At<=x.Current.Value.At)?e.Current.Value.At:x.Current!.Value.At;
    var em=e.Current?.At==at?e.Current:null;var xm=x.Current?.At==at?x.Current:null;
    foreach(var s in g.Step(em,xm))Emit(s.Symbol==0?ew:xw,s);
    if(em.HasValue)e.Next();if(xm.HasValue)x.Next();
   }
  }
  if(generateOnly){Console.WriteLine(JsonSerializer.Serialize(new{classification="RAW_GENERATION_ONLY_VERIFY_HASHES_EXTERNALLY",eurBars=e.Count,xauBars=x.Count}));return;}
  bool pass=true;var reports=new List<object>();
  for(int sid=0;sid<2;sid++){
   var expected=Read(args[3+sid]);var actual=Read(args[5+sid]);
   var families=expected.Select(q=>q.Trend>>8).Concat(actual.Select(q=>q.Trend>>8)).Distinct().OrderBy(q=>q);
   foreach(int family in families){
    var a=actual.Where(q=>q.Trend>>8==family).ToArray();var b=expected.Where(q=>q.Trend>>8==family).ToArray();
    var map=b.ToDictionary(q=>(q.Minute,q.Symbol,q.Side,q.Trend,q.Index));
    int common=0;double atr=0,anchor=0;
    foreach(var q in a){if(!map.TryGetValue((q.Minute,q.Symbol,q.Side,q.Trend,q.Index),out var p))continue;common++;atr=Math.Max(atr,Math.Abs(q.Atr-p.Atr));anchor=Math.Max(anchor,Math.Abs(q.Anchor-p.Anchor));}
    bool ok=common==a.Length&&common==b.Length&&atr<=1e-10&&anchor<=1e-10;pass&=ok;
    reports.Add(new{sid,family,actual=a.Length,expected=b.Length,common,maxAtrError=atr,maxAnchorError=anchor,pass=ok});
   }
   pass&=actual.Length==expected.Length;
  }
  Console.WriteLine(JsonSerializer.Serialize(new{classification="ACTUAL_NATIVE_SOURCE15_RAW_PARITY",eurBars=e.Count,xauBars=x.Count,pass,tolerance=1e-10,reports}));
  if(!pass)throw new Exception("A6C_SOURCE15_MISMATCH");
 }
 internal static void SelfTest(){
  int checks=0;void Check(bool ok,string n){if(!ok)throw new Exception("A6C_FAIL "+n);Console.WriteLine("PASS "+n);checks++;}
  var start=new DateTime(2025,1,6,0,0,0,DateTimeKind.Utc);
  F3mSource15.Signal[] Fixture(int count,bool alter){
   var g=new F3mSource15();var r=new List<F3mSource15.Signal>();
   var rng=new Random(1551);double a=1.1,b=2600;
   for(int i=0;i<count;i++){
    var t=start.AddMinutes(i);double d=(rng.NextDouble()-.5)*.0005;
    double c=a+d,x=b+1000*d+(rng.NextDouble()-.5)*.15;
    if(alter&&i>=120000){c=a-d;x=b-1000*d;}
    var em=new F3mSource15.Minute(t,a,Math.Max(a,c)+.00005,Math.Min(a,c)-.00005,c,.00001);
    var xm=new F3mSource15.Minute(t,b,Math.Max(b,x)+.1,Math.Min(b,x)-.1,x,.26);
    if(i%211!=0||i%503!=0)r.AddRange(g.Step(i%211==0?null:em,i%503==0?null:xm));
    a=c;b=x;
   }
   return r.ToArray();
  }
  var p=Fixture(120000,false);var full=Fixture(125000,false);var altered=Fixture(125000,true);
  var cut=start.AddMinutes(120000);
  Check(p.SequenceEqual(full.Where(q=>q.At<cut)),"physical synthetic prefix");
  Check(p.SequenceEqual(altered.Where(q=>q.At<cut)),"synthetic future perturbation");
  var gen=new F3mSource15();
  var m=new F3mSource15.Minute(start,1,1.1,.9,1,.01);
  gen.Step(m,null);bool bad=false;try{gen.Step(m,null);}catch(ArgumentException){bad=true;}Check(bad,"duplicate minute rejected");
  bad=false;try{gen.Step(m with{At=start.AddMinutes(1)},m with{At=start.AddMinutes(2)});}catch(ArgumentException){bad=true;}Check(bad,"misaligned pair rejected");
  var split=new F3mSource15();
  split.Open(new F3mSource15.Quote(start,1,.01),null);
  bad=false;try{split.Close(m,null,start.AddSeconds(30));}catch(ArgumentException){bad=true;}Check(bad,"premature close rejected");
  bad=false;try{split.Close(m,null,start.AddMinutes(2));}catch(ArgumentException){bad=true;}Check(bad,"delayed close rejected (timely historical contract)");
  bad=false;try{split.Close(m with{O=1.01},null,start.AddMinutes(1));}catch(ArgumentException){bad=true;}Check(bad,"entry open mismatch rejected");
  split.Close(m,null,start.AddMinutes(1));
  Check(split.Open(new F3mSource15.Quote(start.AddMinutes(1),1,.01),null).Length==0,"valid close permits subsequent open");
  Console.WriteLine($"A6D PASS {checks} synthetic fixtures; prefix signals={p.Length}; not historical raw parity");
 }
 sealed record Geometry(int Risk,int Sl,int Tp,int Hold);
 static Dictionary<int,JsonElement> Modules(string path){
  using var d=JsonDocument.Parse(File.ReadAllText(path));
  return d.RootElement[0].GetProperty("Seed").GetProperty("Modules").EnumerateArray().ToDictionary(x=>x.GetProperty("Id").GetInt32(),x=>x.Clone());
 }
 static void EmitAdmitted(BinaryWriter w,F3mSource15.Signal s,int encoded){
  w.Write((s.At-DateTime.UnixEpoch).Ticks/TimeSpan.TicksPerMinute);w.Write(0);w.Write(s.Symbol);w.Write(s.Side);w.Write(1+(encoded<<8));w.Write(s.Atr);w.Write(s.Anchor);
 }
 static F3mSource15.Quote? Quote(F3mSource15.Minute? m)=>m.HasValue?new F3mSource15.Quote(m.Value.At,m.Value.O,m.Value.Spread):null;
 internal static void RunIntegrated(string[] args){
  if(args.Length!=6)throw new ArgumentException("usage --f3m-a6d-integrated eur.csv xau.csv source15_profile.json cp117_profile.json output_dir");
  if(Directory.Exists(args[5]))throw new ArgumentException("A6D_OUTPUT_EXISTS");
  var orig=Modules(args[3]);var bank=Modules(args[4]);var geom=orig.ToDictionary(x=>x.Key,x=>{
   var b=bank[1000+10*x.Key];return new Geometry(x.Value.GetProperty("Risk").GetInt32(),b.GetProperty("Sl").GetInt32(),b.GetProperty("Tp").GetInt32(),b.GetProperty("Hold").GetInt32());
  });
  Directory.CreateDirectory(args[5]);
  var g=new F3mSource15();var books=new[]{new F3mSeedTrialBook(0),new F3mSeedTrialBook(1)};
  int[] raw=new int[2],admitted=new int[2],veto=new int[2],settled=new int[2];
  using var e=new Reader(args[1],0);using var x=new Reader(args[2],1);
  using var re=new BinaryWriter(new FileStream(Path.Combine(args[5],"source15_symbol0.bin"),FileMode.CreateNew));
  using var rx=new BinaryWriter(new FileStream(Path.Combine(args[5],"source15_symbol1.bin"),FileMode.CreateNew));
  using var se=new BinaryWriter(new FileStream(Path.Combine(args[5],"base40057_symbol0.bin"),FileMode.CreateNew));
  using var sx=new BinaryWriter(new FileStream(Path.Combine(args[5],"base40057_symbol1.bin"),FileMode.CreateNew));
  var rw=new[]{re,rx};var sw=new[]{se,sx};
  while(e.Current.HasValue||x.Current.HasValue){
   var at=e.Current.HasValue&&(!x.Current.HasValue||e.Current.Value.At<=x.Current.Value.At)?e.Current.Value.At:x.Current!.Value.At;
   var em=e.Current?.At==at?e.Current:null;var xm=x.Current?.At==at?x.Current:null;
   var signals=g.Open(Quote(em),Quote(xm)); // only entry bid/spread, prior closed features
   for(int sid=0;sid<2;sid++){
    var m=sid==0?em:xm;if(!m.HasValue)continue;
    var book=books[sid];var v=m.Value;var candidates=signals.Where(s=>s.Symbol==sid).ToArray();
    if(book.Pending==0&&candidates.Length==0)continue;
    book.Open(at,v.O,v.Spread);
    foreach(var s in candidates){
     Emit(rw[sid],s);raw[sid]++;var q=geom[s.Family];
     var d=book.Candidate(s.Family,q.Risk,s.Side,s.Atr,s.Anchor,q.Sl,q.Tp,q.Hold);
     if(d.Keep){EmitAdmitted(sw[sid],s,d.EncodedId);admitted[sid]++;}else veto[sid]++;
    }
    // Now and only now expose the just-completed minute to trial settlement.
    settled[sid]+=book.Close(new(at,v.O,v.H,v.L,v.Spread),at.AddMinutes(1));
   }
   g.Close(em,xm,at.AddMinutes(1));
   if(em.HasValue)e.Next();if(xm.HasValue)x.Next();
  }
  foreach(var w in rw.Concat(sw))w.Flush();
  Console.WriteLine(JsonSerializer.Serialize(new{classification="ONE_PASS_HISTORICAL_NATIVE_RAW_AND_SEED_GENERATION_VERIFY_HASHES_EXTERNALLY",eurBars=e.Count,xauBars=x.Count,raw,admitted,veto,settled,pending=books.Select(b=>b.Pending).ToArray()}));
 }
}
