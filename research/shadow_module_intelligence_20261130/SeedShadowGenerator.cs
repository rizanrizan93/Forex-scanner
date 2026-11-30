using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using Rizan.Shadow;
using Rizan.Research;

// Offline, causal signal admission tape generator. Not a native shared-wallet replay.
// EUR/XAU seed module model only. Reads the original full, hash-locked M1 inputs.
static class SeedShadowGenerator {
 static readonly CultureInfo Inv=CultureInfo.InvariantCulture;
 static readonly string[] PriceNames={"eur_2012_2026.csv","xau_2012_2026.csv"};
 static readonly string[] PriceSha={"710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5","defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7"};
 static readonly double[] Stops={.35,.75,1.25},Targets={1.5,2,3,4,5,8};
 static readonly int[] Holds={30,60,120,240,480},Universes={7,1,2,4,3,6,5};
 sealed record Module(int Id,int Sl,int Tp,int Hold,int Risk);
 sealed record Seed(int Base,int Sl,int Tp,int Hold,int Trend,int Session,int Risk,int Universe,int Day,int Threshold,
   int Direction,bool SeedOnly,double HandoffEquity,Module[] Modules,double EntrySizingBuffer=.05);
 sealed record Profile(string Id,int Year,int EndYear,Seed Seed);
 sealed record Point(long Minute,int Symbol,int Side,int Trend,double Atr,double Anchor);
 sealed record SignalRank(long Minute,int Symbol,int Side,int Module,double Score,double Scale,int GlobalSamples,int ContextSamples,bool Warmup,int Regime);
 sealed record Output(SignalRank[] Ranks,ShadowResult[] Outcomes,ShadowAudit Audit,MarketObservation[] Markets,int MissingSignals,int TotalSignals,int Bars,int WarmupBlocks);
 static string Sha(string path){using var f=File.OpenRead(path);return Convert.ToHexString(SHA256.HashData(f)).ToLowerInvariant();}
 static DateTime At(long minute)=>DateTime.UnixEpoch.AddMinutes(minute);
 static double D(string x)=>double.Parse(x,NumberStyles.Float,Inv);
 static bool InSession(DateTime t,int s,int z)=>z==0?t.Hour<20:z==1?s==0?t.Hour>=7&&t.Hour<12:t.Hour>=12&&t.Hour<17:z==2?t.Hour>=7&&t.Hour<12:t.Hour>=12&&t.Hour<17;
 static Point[] ReadTape(string file,int sym,Profile p,DateTime cutoff){
  using var f=new BinaryReader(File.OpenRead(file));if(f.BaseStream.Length%40!=0)throw new Exception("BAD_TAPE");
  var a=new List<Point>();long last=long.MinValue;
  while(f.BaseStream.Position<f.BaseStream.Length){
   long m=f.ReadInt64();f.ReadInt32();int s=f.ReadInt32(),side=f.ReadInt32(),trend=f.ReadInt32();double atr=f.ReadDouble(),anchor=f.ReadDouble();
   if(m<last||s!=sym||side!=1&&side!=-1||!double.IsFinite(atr)||atr<=0||!double.IsFinite(anchor)||anchor<=0)throw new Exception("BAD_TAPE_RECORD");
   last=m;var t=At(m);
   if(t.Year<p.Year||t>=cutoff||(trend&(1<<p.Seed.Trend))==0||p.Seed.Direction==1&&side<0||p.Seed.Direction==2&&side>0||!InSession(t,s,p.Seed.Session))continue;
   a.Add(new(m,s,side,trend,atr,anchor));
  }
  if(a.GroupBy(x=>(x.Minute,x.Symbol,x.Side,x.Trend>>8)).Any(g=>g.Count()!=1))throw new Exception("DUPLICATE_SIGNAL_KEY");
  return a.ToArray();
 }
 static IEnumerable<MinuteBar> Bars(string file,int sym,DateTime cutoff){
  foreach(var line in File.ReadLines(file).Skip(1)){
   var p=line.Split(',');var t=DateTime.Parse(p[0],Inv,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal);
   if(t>=cutoff)yield break;
   yield return new((Asset)sym,t,t.AddMinutes(1),D(p[1]),D(p[2]),D(p[3]),D(p[4]),sym==0?.00001:D(p[5]));
  }
 }
 static Regime Map(MarketRegime m)=>m switch {MarketRegime.Bull=>Regime.Bull,MarketRegime.Bear=>Regime.Bear,MarketRegime.Range=>Regime.Range,MarketRegime.VolatilityShock=>Regime.Shock,_=>Regime.Unknown};
 static Output Run(Profile p,int sym,Point[] signals,IEnumerable<MinuteBar> bars,RankConfig rankCfg,DetectorConfig detCfg){
  var modules=p.Seed.Modules.ToDictionary(x=>x.Id);
  ModuleKey Key(Point x)=>new((x.Trend>>8).ToString(Inv),(Asset)sym,(Side)x.Side);
  var specs=signals.Select(Key).Distinct().Select(k=>{var m=modules[int.Parse(k.Module,Inv)];return new ModuleSpec(k,Stops[m.Sl],Targets[m.Tp],Holds[m.Hold],p.Seed.EntrySizingBuffer,true);}).ToArray();
  var book=new ShadowBook(specs);var ranker=new AdaptiveRanker(rankCfg);
  var detector=new CausalDailyRegimeDetector(detCfg);
  var results=new List<ShadowResult>();var ranks=new List<SignalRank>();
  var markets=new List<MarketObservation>();var daily=new Queue<DailyBar>();DateTime day=DateTime.MinValue,last=DateTime.MinValue;
  double o=0,h=0,l=0,c=0;MarketObservation? market=null;
  int ix=0,missing=0,count=0,warm=0;
  foreach(var b in bars){
   if(b.At<=last)throw new Exception("INPUT_REWIND");last=b.At;count++;
   if(day!=b.At.Date){
    if(day!=DateTime.MinValue)daily.Enqueue(new(day.AddDays(1),day.AddDays(1),o,h,l,c));
    day=b.At.Date;o=b.O;h=b.H;l=b.L;c=b.C;
   }else{h=Math.Max(h,b.H);l=Math.Min(l,b.L);c=b.C;}
   while(daily.Count>0&&daily.Peek().AvailableUtc<b.At){market=detector.Observe(b.At,daily.Dequeue()).Market;markets.Add(market);}
   Regime regime=market!=null&&b.At-market.ClosedUtc<=TimeSpan.FromHours(96)?Map(market.Regime):Regime.Unknown;
   long minute=(b.At.Ticks-DateTime.UnixEpoch.Ticks)/TimeSpan.TicksPerMinute;
   while(ix<signals.Length&&signals[ix].Minute<minute){missing++;ix++;}
   while(ix<signals.Length&&signals[ix].Minute==minute){
    var s=signals[ix++];var k=Key(s);
    // Current bar's high/low/close is NOT supplied to ranking or signal submission.
    // It is consumed by CompleteBar only after the minute is closed.
    var r=ranker.Evaluate(b.At,k,regime,true);if(regime==Regime.Unknown)warm++;
    ranks.Add(new(minute,sym,s.Side,s.Trend>>8,r.Score,r.Allowed?r.RiskScale:0,r.GlobalSamples,r.ContextSamples,r.Warmup,(int)regime));
    book.Submit(b.At,new($"{p.Seed.Base}:{minute}:{sym}:{s.Side}:{s.Trend>>8}",k,b.At,b.At,regime,s.Atr,s.Anchor));
   }
   foreach(var r in book.CompleteBar(b.AvailableUtc,b)){ranker.Publish(b.AvailableUtc,r);results.Add(r);}
  }
  missing+=signals.Length-ix;
  return new(ranks.ToArray(),results.ToArray(),book.Audit(),markets.ToArray(),missing,signals.Length,count,warm);
 }
 static void WriteRanks(string path,int b,IEnumerable<SignalRank> rows){
  using var f=new StreamWriter(path);f.WriteLine("base,minute,symbol,side,module,score,scale");
  foreach(var x in rows.OrderBy(x=>x.Minute).ThenBy(x=>x.Symbol).ThenBy(x=>x.Module).ThenBy(x=>x.Side))
   f.WriteLine(FormattableString.Invariant($"{b},{x.Minute},{x.Symbol},{x.Side},{x.Module},{x.Score:R},{x.Scale:R}"));
 }
 static string Canonical(IEnumerable<SignalRank> r)=>JsonSerializer.Serialize(r);
 static void SelfTest(){
  var p=new Profile("test",2012,2018,new(999,2,2,1,0,0,2,4,2,3,0,true,100000,new[]{new Module(1,2,2,1,2)},.15));
  DateTime start=new(2012,1,2,8,0,0,DateTimeKind.Utc);
  var bars=Enumerable.Range(0,120).Select(i=>new MinuteBar(Asset.Xau,start.AddDays(i),start.AddDays(i).AddMinutes(1),100+i*.1,100.2+i*.1,99.9+i*.1,100.1+i*.1,.02)).ToArray();
  var sig=bars.Select(b=>new Point((b.At.Ticks-DateTime.UnixEpoch.Ticks)/TimeSpan.TicksPerMinute,1,1,257,1,b.O-1)).ToArray();
  var rc=new RankConfig(MinGlobal:2,MinContext:1);var dc=new DetectorConfig(Fast:3,Slow:10,SlopeBars:2,VolatilityWindow:30);
  var full=Run(p,1,sig,bars,rc,dc);var pre=Run(p,1,sig.Take(70).ToArray(),bars.Take(70),rc,dc);
  if(Canonical(full.Ranks.Take(70))!=Canonical(pre.Ranks)||pre.Outcomes.Any(x=>x.AvailableUtc>bars[69].AvailableUtc))throw new Exception("GENERATOR_PREFIX");
  if(full.Ranks.Length!=120||full.MissingSignals!=0||full.Outcomes.Length==0)throw new Exception("GENERATOR_EMPTY");
  Console.WriteLine("PASS streaming_rank_generator_prefix_and_settlement; SYNTHETIC ONLY");
 }
 public static void Main(string[] args){
  if(args.Length==1&&args[0]=="--selftest"){SelfTest();return;}
  if(args.Length<5||args.Length>7)throw new ArgumentException("profile.json seed_dir private_input_dir output_dir cutoff_utc [rank_config.json] [detector_config.json]");
  var p=JsonSerializer.Deserialize<Profile[]>(File.ReadAllText(args[0]))!.Single();if(p.Seed.Modules==null||p.Seed.Modules.Length==0)throw new Exception("MODULE_PROFILE_REQUIRED");
  if(p.Seed.Universe<0||p.Seed.Universe>=Universes.Length||(Universes[p.Seed.Universe]&4)!=0)throw new Exception("ONLY_EUR_XAU_SEED_SUPPORTED");
  DateTime cutoff=DateTime.Parse(args[4],Inv,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal);
  if(cutoff>new DateTime(2026,11,13,3,0,0,DateTimeKind.Utc)||cutoff.Minute!=0||cutoff.Second!=0)throw new Exception("INVALID_CUTOFF");
  var rc=args.Length>=6?JsonSerializer.Deserialize<RankConfig>(File.ReadAllText(args[5]))!:new RankConfig();
  var dc=args.Length>=7?JsonSerializer.Deserialize<DetectorConfig>(File.ReadAllText(args[6]))!:new DetectorConfig();
  Directory.CreateDirectory(args[3]);var manifest=new List<object>();var ranks=new List<SignalRank>();var outcomes=new List<ShadowResult>();MarketObservation[]? xauMarkets=null;
  for(int sym=0;sym<2;sym++){
   if((Universes[p.Seed.Universe]&(1<<sym))==0)continue;
   string input=Path.Combine(args[2],PriceNames[sym]);if(Sha(input)!=PriceSha[sym])throw new Exception("PRIVATE_PRICE_SHA_MISMATCH");
   string tape=Path.Combine(args[1],$"base{p.Seed.Base}_symbol{sym}.bin");
   var sig=ReadTape(tape,sym,p,cutoff);var x=Run(p,sym,sig,Bars(input,sym,cutoff),rc,dc);
   if(x.MissingSignals!=0)throw new Exception("MISSING_SIGNAL_PRICE_BAR");
   ranks.AddRange(x.Ranks);outcomes.AddRange(x.Outcomes);if(sym==1)xauMarkets=x.Markets;
   manifest.Add(new{Symbol=sym,PriceSha=PriceSha[sym],TapeSha=Sha(tape),x.TotalSignals,x.Bars,x.WarmupBlocks,x.Audit,Outcomes=x.Outcomes.Length});
  }
  string rankPath=Path.Combine(args[3],"seed_shadow_ranks.csv");WriteRanks(rankPath,p.Seed.Base,ranks);
  string outcomePath=Path.Combine(args[3],"seed_shadow_outcomes.jsonl");
  File.WriteAllLines(outcomePath,outcomes.OrderBy(x=>x.AvailableUtc).ThenBy(x=>x.Id).Select(x=>JsonSerializer.Serialize(x)));
  string? marketSha=null;if(xauMarkets!=null){string mp=Path.Combine(args[3],"xau_market_observations.json");File.WriteAllText(mp,JsonSerializer.Serialize(xauMarkets));marketSha=Sha(mp);}
  var report=new{MarketSha=marketSha,Classification="FOUR_PATH_UNIT_RISK_SHADOW_NOT_NATIVE_PARITY",Profile=p.Id,ProfileSha=Sha(args[0]),Cutoff=cutoff,RankConfig=rc,DetectorConfig=dc,Assets=manifest,RankSha=Sha(rankPath),OutcomeSha=Sha(outcomePath)};
  File.WriteAllText(Path.Combine(args[3],"shadow_manifest.json"),JsonSerializer.Serialize(report,new JsonSerializerOptions{WriteIndented=true}));
  Console.WriteLine(JsonSerializer.Serialize(report));
 }
}
