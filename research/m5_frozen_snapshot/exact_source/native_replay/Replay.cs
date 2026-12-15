using System.Globalization;
using System.Reflection;
using System.Text.Json;
using cAlgo.API;
using Rizan.Portfolio;
using X=Rizan.Portfolio.Xau;
using E=Rizan.Portfolio.Eur;

if(args.Length==1&&args[0]=="--filter-selftest"){BtcResearchFilter.SelfTest();return;}
if(args.Length==1&&args[0]=="--v3-selftest"){V3SelfTest.Run();SpeedCacheSelfTest.Run();return;}
if(args.Length==1&&args[0]=="--adaptive-growth-selftest"){AdaptiveGrowthBrain.SelfTest();return;}
if(args.Length==1&&args[0]=="--bear-selftest"){NativeBearAdmission.SelfTest();return;}
if(args.Length==1&&args[0]=="--cp201-selftest"){CP201PortfolioSelector.SelfTest();return;}
if(args.Length==1&&args[0]=="--cp198-selftest"){AdaptiveGrowthBrain.HybridSelfTest();return;}
if(args.Length==1&&args[0]=="--cp187-selftest"){AdaptiveGrowthBrain.ReferenceSelfTest();return;}
if(args.Length==1&&args[0]=="--early-risk-selftest"){EarlyRiskPolicy.SelfTest();return;}
BrokerCalendar.CloseHour=int.Parse(Environment.GetEnvironmentVariable("BTC_FRIDAY_CLOSE_UTC_HOUR")??"22");
Period.StartYear=args.Length>4?int.Parse(args[4]):2012;int maxYear=args.Length>3&&args[3]=="smoke"?Period.StartYear:args.Length>5?int.Parse(args[5]):2026;var bdata=Data.LoadBtc(Environment.GetEnvironmentVariable("BTC_INPUT")!);BtcResearchFilter.Initialize(bdata);var cache=Environment.GetEnvironmentVariable("BTC_SIGNAL_CACHE");var btape=cache!=null?JsonSerializer.Deserialize<Dictionary<DateTime,BtcSignal>>(File.ReadAllText(cache))!:BtcCore.Signals(BtcCore.Aggregate(bdata.Rows.Select(v=>new BtcBar(v.At,v.Open,v.High,v.Low,v.Close)).ToList(),60),BtcCore.Aggregate(bdata.Rows.Select(v=>new BtcBar(v.At,v.Open,v.High,v.Low,v.Close)).ToList(),240));
btape=ResearchBtc.Attach(bdata,btape,args[2],args.Length>3&&args[3]=="btc_export");File.WriteAllText(args[2]+".btc_signals.json",JsonSerializer.Serialize(btape));if(args.Length>3&&args[3]=="btc_export")return;GC.Collect();var xdata=Data.Load(args[0],true,maxYear);GC.Collect();var edata=Data.Load(args[1],false,maxYear);GC.Collect();
Console.WriteLine($"INPUT XAU={xdata.Rows.Length} EUR={edata.Rows.Length}");
var xtape=Data.XauTape(xdata);xtape=ResearchXau.Attach(xtape,ResearchXau.Generate(xdata),args[2]);GC.Collect();var etape=Data.EurTape(edata);GC.Collect();if(Environment.GetEnvironmentVariable("RESEARCH_ROUTER_EXPORT_ONLY")=="1")return;
Console.WriteLine($"CP198C_FRESH_TAPES XAU={xtape.Signals.Count} EUR={etape.Signals.Count} START={Period.StartYear} MAX={maxYear}");
    if(xtape.Signals.Keys.Any(t=>t<xdata.Rows[0].At||t>xdata.Rows[^1].At.AddMinutes(1))||etape.Signals.Keys.Any(t=>t<edata.Rows[0].At||t>edata.Rows[^1].At.AddMinutes(1)))throw new Exception("CP198C_OUTSIDE_INPUT_TAPE");
var btcCompression=ResearchBtc.Compression(bdata);Console.WriteLine("BTC_BULL_COMPRESSION_CANDIDATES "+btcCompression.Count);File.WriteAllText(args[2]+".btc_compression_signals.json",JsonSerializer.Serialize(btcCompression));
var requested=args.Length>3?args[3]:"smoke";
double cost=double.Parse(Environment.GetEnvironmentVariable("RESEARCH_COST")??"1",CultureInfo.InvariantCulture);
string path=Environment.GetEnvironmentVariable("RESEARCH_PATH")??"A";
var profiles=JsonSerializer.Deserialize<AnnualCase[]>(File.ReadAllText(Environment.GetEnvironmentVariable("RESEARCH_CONFIGS")!))!;
var reports=new List<object>();
foreach(var profile in profiles)foreach(char way in path){
 if(profile.BtcBatchOrders<1||profile.BtcBatchOrders>128||profile.BtcBatchRisk<=0||profile.BtcBatchRisk>.025||profile.BtcBatchMargin<=0||profile.BtcBatchMargin>.1||profile.GrowthRisk<=0||profile.GrowthRisk>20.75||profile.XauRisk<=0||profile.XauRisk>1.65||profile.EurRisk<=0||profile.EurRisk>.8)throw new Exception("V8_PROFILE_OUTSIDE_RESEARCH_BOUNDS");EarlyPolicy.Mask=profile.EarlyXauOff?5:profile.EarlyMask;EarlyPolicy.Threshold=profile.EarlyThreshold;BtcResearchFilter.Configure(profile.BtcBuyRsiMax,profile.BtcBuyEfficiencyMin,profile.BtcSellRsiMin);AddonSettings.Current=profile.Addon;Period.StartYear=profile.Year;SeedSettings.Current=profile.Seed;SeedSettings.LastYear=profile.EndYear??profile.Year;MacroDirection.Configure(profile.Mode,Environment.GetEnvironmentVariable("MACRO_DATA")!);RP.C=MacroDirection.Profile(FrozenR3.Create());if(!FrozenR3.Matches())throw new Exception("NATIVE_FROZEN_PROFILE_MISMATCH");RP.C=RP.C with{BtcBuyTarget=profile.BtcBuyTarget,BtcSellTarget=profile.BtcSellTarget,BtcBuyHours=profile.BtcBuyHours,EurTarget=profile.EurTarget,BtcBatchOrders=profile.BtcBatchOrders,BtcBatchSeconds=profile.BtcBatchSeconds,BtcBatchRisk=profile.BtcBatchRisk,BtcBatchMargin=profile.BtcBatchMargin,BtcBatchZone=profile.BtcBatchZone,BtcBuyStop=profile.BtcBuyStop,BtcSellStop=profile.BtcSellStop,BtcSellHours=profile.BtcSellHours,XauTarget=profile.XauTarget,XauStop=profile.XauStop,XauRisk=profile.XauRisk,EurRisk=profile.EurRisk,EurBE=profile.EurBE,EurStop=profile.EurStop};EarlyRiskPolicy.Configure(profile.EarlyRiskMask,profile.EarlyRiskLook,profile.EarlyRiskThreshold,profile.EarlyRiskFactor,profile.EarlyRiskLimit);ReplaySizing.Reset();var scenario=new Scenario(profile.Id+"_"+way,200,cost,2,way=='A',profile.GrowthRisk,true,true,false,profile.EndYear??profile.Year,true);
 if(AdaptiveGrowthBrain.Enabled&&(profiles.Length!=1||path.Length!=1))throw new Exception("GROWTH_BRAIN_SINGLE_CASE_REQUIRED");
 var selectedBtc=profile.AddBtcBullCompression?ResearchBtc.MergeCompression(btape,btcCompression):btape;
 AdaptiveGrowthBrain.Build(xdata,edata,bdata,xtape,etape,selectedBtc,args[2],profile.EndYear??profile.Year);
 if(AdaptiveGrowthBrain.Enabled&&Environment.GetEnvironmentVariable("RESEARCH_GROWTH_BRAIN_EXPORT_ONLY")=="1")return;
 var xauSelected=xtape;
 if(NativeBearAdmission.Enabled){
  if(NativeBearAdmission.Mode!="drawdown")throw new Exception("CP135A_REQUIRES_FROZEN_DRAWDOWN_VARIANT");
  var daily=NativeBearAdmission.Build(NativeBearAdmission.Aggregate(xdata.Rows));
  var selected=xtape.Signals.Where(p=>((X.Signal)p.Value.Signal).Side>0||NativeBearAdmission.Allowed(daily,p.Key)).ToDictionary(p=>p.Key,p=>p.Value);
  if(xtape.Signals.Any(p=>((X.Signal)p.Value.Signal).Side>0&&!selected.ContainsKey(p.Key)))throw new Exception("CP135A_BUY_CHANGED");
  int oldSell=xtape.Signals.Count(p=>((X.Signal)p.Value.Signal).Side<0),newSell=selected.Count(p=>((X.Signal)p.Value.Signal).Side<0);
  Console.Error.WriteLine($"CP135A_XAU_SELL_GATE original={oldSell} selected={newSell} BUY={selected.Count-newSell}");
  xauSelected=new Tape(selected,xtape.Confirmations);
 }
 if(Environment.GetEnvironmentVariable("RESEARCH_CP199_PROVENANCE")=="1"){
    var nativeProvenance=new{
      Schema="CP199A_NATIVE_SELECTED_TAPES_V1",
      Profile=profile.Id,Start=profile.Year,End=profile.EndYear??profile.Year,Cost=cost,
      Xau=xauSelected.Signals.OrderBy(k=>k.Key).Select(k=>new{At=k.Key,Signal=(X.Signal)k.Value.Signal,Added=ResearchXau.IsAdded(k.Key)}).ToArray(),
      Eur=etape.Signals.OrderBy(k=>k.Key).Select(k=>new{At=k.Key,Signal=(E.Signal)k.Value.Signal}).ToArray(),
      Btc=selectedBtc.OrderBy(k=>k.Key).Select(k=>new{At=k.Key,Signal=k.Value}).ToArray()};
    string auditPath=Path.Combine(Path.GetDirectoryName(args[2])!,profile.Id+"_"+way+"_cost"+cost.ToString(CultureInfo.InvariantCulture)+".provenance.json.gz");
    using(var f=File.Create(auditPath))using(var gz=new System.IO.Compression.GZipStream(f,System.IO.Compression.CompressionLevel.Fastest))JsonSerializer.Serialize(gz,nativeProvenance);
  }
  var engine=new Simulation(scenario,xdata,edata,xauSelected,etape,bdata,selectedBtc);var result=engine.Run();AdaptiveGrowthBrain.Finish();
 string output=Path.Combine(Path.GetDirectoryName(args[2])!,profile.Id+"_"+way+"_cost"+cost.ToString(CultureInfo.InvariantCulture)+".json.gz");
 using(var f=File.Create(output))using(var gz=new System.IO.Compression.GZipStream(f,System.IO.Compression.CompressionLevel.Fastest))JsonSerializer.Serialize(gz,result);
 reports.Add(new{Profile=profile,Path=way.ToString(),Cost=cost,File=output,Summary=engine.Summary});
 File.WriteAllText(args[2]+".metrics.json",JsonSerializer.Serialize(reports));Console.WriteLine(JsonSerializer.Serialize(new{Profile=profile,Path=way.ToString(),Summary=engine.Summary}));
}
File.WriteAllText(args[2],JsonSerializer.Serialize(reports));

record AnnualCase(string Id,string Mode,int Year,SeedConfig? Seed=null,double GrowthRisk=20.75,int? EndYear=null,SeedConfig? Addon=null,bool EarlyXauOff=false,int EarlyMask=7,double EarlyThreshold=1000,double BtcBuyTarget=12,double BtcSellTarget=2,double BtcBuyHours=128,double EurTarget=10,double BtcBuyRsiMax=100,double BtcBuyEfficiencyMin=.2,double BtcSellRsiMin=30,bool AddBtcBullCompression=false,int BtcBatchOrders=32,int BtcBatchSeconds=180,double BtcBatchRisk=.025,double BtcBatchMargin=.1,double BtcBatchZone=.5,double BtcBuyStop=2,double BtcSellStop=1.5,double BtcSellHours=8,double XauTarget=4.5,double XauStop=2.4,double XauRisk=1.65,double EurRisk=.8,double EurBE=3,double EurStop=.845,int EarlyRiskMask=0,int EarlyRiskLook=8,double EarlyRiskThreshold=.5,double EarlyRiskFactor=.25,double EarlyRiskLimit=1000);
static class EarlyPolicy { public static int Mask=7;public static double Threshold=1000; }
record struct Row(DateTime At,double Open,double High,double Low,double Close,double Spread,int Roll,bool BuyOk,bool SellOk);
record Scenario(string Name,int Leverage,double Cost,double Delay,bool Adverse,double Risk,bool Xau,bool Eur,bool Bypass,int LastYear,bool Btc);
record SignalPoint(object Signal,double Fast=0,double Slow=0);
sealed record Tape(Dictionary<DateTime,SignalPoint> Signals,Dictionary<DateTime,int> Confirmations);
sealed class Data
{
 public Row[] Rows=Array.Empty<Row>();
 public static Data LoadBtc(string path){var rows=new Row[File.ReadLines(path).Skip(1).Count()];int n=0;foreach(var line in File.ReadLines(path).Skip(1)){var p=line.Split(',');rows[n++]=new(DateTime.Parse(p[0],CultureInfo.InvariantCulture,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal),double.Parse(p[1],CultureInfo.InvariantCulture),double.Parse(p[2],CultureInfo.InvariantCulture),double.Parse(p[3],CultureInfo.InvariantCulture),double.Parse(p[4],CultureInfo.InvariantCulture),0,0,false,false);}if(n!=rows.Length)throw new Exception("CP177_ROW_COUNT_MISMATCH");return new(){Rows=rows};}
 public static Data Load(string path,bool xau,int maxYear){int count=0;foreach(var line in File.ReadLines(path).Skip(1)){var cut=line.IndexOf(',');var at=DateTime.Parse(line.AsSpan(0,cut),CultureInfo.InvariantCulture,DateTimeStyles.AdjustToUniversal|DateTimeStyles.AssumeUniversal);if(at.Year>maxYear)break;count++;}var rows=new Row[count];int n=0;foreach(var line in File.ReadLines(path).Skip(1)){var p=line.Split(',');var at=DateTime.Parse(p[0],CultureInfo.InvariantCulture,DateTimeStyles.AdjustToUniversal|DateTimeStyles.AssumeUniversal);if(at.Year>maxYear)break;rows[n++]=new(at,double.Parse(p[1],CultureInfo.InvariantCulture),double.Parse(p[2],CultureInfo.InvariantCulture),double.Parse(p[3],CultureInfo.InvariantCulture),double.Parse(p[4],CultureInfo.InvariantCulture),xau?double.Parse(p[5],CultureInfo.InvariantCulture):.00001,xau?int.Parse(p[6]):0,xau&&p[7]=="1",xau&&p[8]=="1");}if(n!=rows.Length)throw new Exception("CP177_ROW_COUNT_MISMATCH");return new(){Rows=rows};}
 public static Tape XauTape(Data d){
  var raw=d.Rows.Select(r=>new X.Candle(r.At,r.Open,r.High,r.Low,r.Close)).ToList();var end=raw[^1].End(1);var m5=X.FrozenCore.Aggregate(raw,5,end);var m15=X.FrozenCore.Aggregate(raw,15,end);var h1=X.FrozenCore.Aggregate(raw,60,end);var atr=X.FrozenCore.Atr(m5);var candidates=X.FrozenCore.XauRaw(m5,atr,X.FrozenCore.AlignStrict(h1,60,m5),X.FrozenCore.AlignStrict(m15,15,m5));var signals=new Dictionary<DateTime,SignalPoint>();int hj=-1,mj=-1;
  for(int i=0;i<m5.Count;i++){var at=m5[i].End(5);while(hj+1<h1.Count&&h1[hj+1].End(60)<=at)hj++;while(mj+1<m15.Count&&m15[mj+1].End(15)<=at)mj++;if(i+1<100||hj+1<200||mj+1<200||at.Year<Period.StartYear||at.Hour<ReplaySizing.StartHour||at.Hour>=17||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday)continue;var v=candidates[i];int side=v.Sell?-1:v.Buy?1:0;if(side!=0)signals[at]=new(new X.Signal(at,side,0,atr[i],side==1?v.BuyAnchor:v.SellAnchor));}
  var c5=m5.Where(x=>x.Count==5).ToList();var c15=m15.Where(x=>x.Count==15).ToList();var c60=h1.Where(x=>x.Count==60).ToList();var s15=X.FrozenCore.Strict(c15);var s60=X.FrozenCore.Strict(c60);var confirm=new Dictionary<DateTime,int>();hj=mj=-1;
  for(int i=1;i<c5.Count;i++){var a=c5[i];var at=a.End(5);while(hj+1<c60.Count&&c60[hj+1].End(60)<=at)hj++;while(mj+1<c15.Count&&c15[mj+1].End(15)<=at)mj++;if(hj<2||mj<1||(at-c15[mj].End(15)).TotalMinutes>15||(at-c60[hj].End(60)).TotalMinutes>60)continue;var b=c15[mj];int side=s60[hj];if(side!=s15[mj]||side==0)continue;if(side==1?a.Close>c5[i-1].High&&a.Close>a.Open&&b.Close>c15[mj-1].High&&b.Close>b.Open:a.Close<c5[i-1].Low&&a.Close<a.Open&&b.Close<c15[mj-1].Low&&b.Close<b.Open)confirm[at]=side;}
  int parity=0;foreach(var p in signals.Values.Take(12)){var s=(X.Signal)p.Signal;var v=X.FrozenCore.XauSignal(raw.Where(r=>r.OpenUtc<s.AtUtc).ToList(),s.AtUtc);if(v==null||v.Side!=s.Side||Math.Abs(v.Atr-s.Atr)>1e-8||Math.Abs(v.Anchor-s.Anchor)>1e-8)throw new Exception("XAU_SIGNAL_PARITY");parity++;}Console.WriteLine("XAU_SIGNAL_PARITY="+parity);
  var strictH=X.FrozenCore.Strict(h1);int extraH=-1;
  for(int i=14;i<m5.Count;i++){
   var at=m5[i].End(5);while(extraH+1<h1.Count&&h1[extraH+1].End(60)<=at)extraH++;
   if(extraH<199||signals.ContainsKey(at)||!CompressionEntry.EligibleTime(at))continue;
   var extra=CompressionEntry.Evaluate(m5,atr,i,strictH[extraH],at,h1[extraH].Count);
   if(extra!=null)signals[at]=new(extra);
  }
  Console.WriteLine("GENERATED_F005_SIGNALS="+signals.Count);return new(signals,confirm);
 }
 public static Tape EurTape(Data d){
  var raw=d.Rows.Select(r=>new E.Candle(r.At,r.Open,r.High,r.Low,r.Close)).ToList();
  var sourceState=new E.EurState();var sourceFeatures=E.FrozenCore.EurFeatures(raw,raw[^1].End(1),sourceState);
  var sourceSignals=sourceFeatures.Select(E.FrozenCore.EurSignal).OfType<E.Signal>().ToDictionary(v=>v.AtUtc);
  var signals=new Dictionary<DateTime,SignalPoint>();var state=new E.EurState();int compared=sourceFeatures.Count;
  for(int i=0;i<raw.Count;i++){
   var b=raw[i];if(i>0&&state.Virtual!=null){var result=E.FrozenCore.VirtualStep(state.Virtual,raw[i-1]);if(result!=null){state.Fast=2d/3*result.Value.R+state.Fast/3;state.Slow=2d/9*result.Value.R+7d/9*state.Slow;state.LastExitUtc=result.Value.AtUtc;state.Virtual=null;}}
   if(!sourceSignals.TryGetValue(b.OpenUtc,out var sig))continue;
   signals[b.OpenUtc]=new(sig,state.Fast,state.Slow);
   if(state.Virtual==null&&(state.LastExitUtc==default||b.OpenUtc>state.LastExitUtc))state.Virtual=new(){AtUtc=sig.AtUtc,LastUtc=sig.AtUtc,LastClose=b.Open,Side=sig.Side,Distance=sig.Distance,Entry=b.Open+(sig.Side==1?.00012:0)+sig.Side*.00001};
  }
  Console.WriteLine("EUR_FEATURE_PARITY="+compared);return new(signals,new());
 }
 public int Lower(DateTime at){int lo=0,hi=Rows.Length;while(lo<hi){int mid=(lo+hi)/2;if(Rows[mid].At<at)lo=mid+1;else hi=mid;}return lo;}
}

sealed class Host:RizanPortfolio {}
sealed class Leg
{
 readonly Host HostClock;public EngineContext Context;public bool IsXau;public string Symbol=>IsXau?"XAUUSD":"EURUSD";public string Prefix=>IsXau?FrozenR3.XauPrefix:FrozenR3.EurPrefix;public Type Type;public WebSocketClient Socket=new();public int Sent;public long Remote;public Queue<(DateTime Due,long Client)> Acks=new();public object? Tracked;public double EntryBalance;public int BudgetAborts;
 public dynamic State=>Type.GetField("_state",BindingFlags.Instance|BindingFlags.NonPublic)!.GetValue(Context)!;
 public dynamic? Basket=>State.Basket;
 public bool AccountingBlocked;public bool Active=>!AccountingBlocked&&((!(bool)State.Quarantined&&Basket!=null)||Acks.Count>0||HostClock.Positions.Any(p=>p.SymbolName==Symbol));
 public Leg(EngineContext c,bool xau,Host host){HostClock=host;Context=c;IsXau=xau;Type=xau?typeof(X.RizanRobot):typeof(E.RizanRobot);object state=xau?new X.Checkpoint{ContractHash=X.FrozenContract.Xau.Hash,ExecutionModel="XAU_BATCH_SEND_REF_COOLDOWN_V1",AccountNumber=host.Account.Number,Symbol="XAUUSD",PeakEquity=host.Account.Equity}:new E.Checkpoint{ContractHash=E.F0245Policy.ConfigHash,ExecutionModel=E.EurBatchExecution.Model,AccountNumber=host.Account.Number,Symbol="EURUSD",PeakEquity=host.Account.Equity};Set("_state",state);Set("_storageKey",Prefix.Replace("_","")+" fixture");Set("_bridge",Socket);Set("_bridgeReady",true);}
 public void Set(string n,object v)=>Type.GetField(n,BindingFlags.Instance|BindingFlags.NonPublic)!.SetValue(Context,v);
 public void Call(string n,params object[] args){try{Type.GetMethod(n,BindingFlags.Instance|BindingFlags.NonPublic)!.Invoke(Context,args);}catch(TargetInvocationException e){throw e.InnerException!;}}
 public void Pump(DateTime ignored,double delay){for(int repeat=0;repeat<100;repeat++){var at=HostClock.Server.TimeInUtc;while(Sent<Socket.Sent.Count){using var doc=JsonDocument.Parse(Socket.Sent[Sent++]);if(doc.RootElement.GetProperty("type").GetString()=="save")Acks.Enqueue((at.AddSeconds(delay),doc.RootElement.GetProperty("client_revision").GetInt64()));}if(Sent==Socket.Sent.Count){Socket.Sent.Clear();Sent=0;}if(Acks.Count==0||Acks.Peek().Due>at)return;var a=Acks.Dequeue();Call("ReceiveBridge",JsonSerializer.Serialize(new{type="ack",revision=++Remote,client_revision=a.Client}));}throw new Exception("ACK_LOOP");}
}

sealed class Simulation
{
 // Every synthetic second is inspected. Execute source at endpoints, order/ACK,
 // bracket, add-depth and first 2R events. Between these events all quotes and
 // account marks are linear and there is no state transition. Slow mode is the
 // reference for proving identical ledger and drawdown results.
 static readonly bool Fast=Environment.GetEnvironmentVariable("RIZAN_REPLAY_SLOW")!="1";
 DateTime _clock,_lastDataAt;int _lastProgressMonth;long _inputSteps;long BrokerMarketEvents,BrokerRequestsWithDelay;long SyntheticSeconds,AckWaitingSeconds,MovingQuotesWhileAckPending;readonly Scenario cfg;readonly Data xd,ed,bd;readonly Dictionary<DateTime,BtcSignal> bt;readonly HashSet<long> btcClosed=new();int historyCursor;readonly Dictionary<int,DateTime> btcFunding=new();readonly List<object> curve=new();readonly List<object> cashEvents=new();double lastCash=100;readonly Tape xt,et;readonly Host host=new();readonly List<Leg> legs=new();readonly List<Trade> trades=new();readonly HashSet<string> recorded=new();readonly Dictionary<int,(double Peak,double DD)> yearRisk=new();readonly List<CashFlow> cashFlows=new();readonly Dictionary<int,double> yearBalances=new();readonly Dictionary<int,(double Peak,double DD)> yearNavRisk=new();int lastYear=Period.StartYear,nextDepositYear=2016;double units=1,navPeak=100,navDD;double minimumEquity=100;readonly HashSet<string> seenErrors=new();readonly List<object> errors=new();double peak=100,dd,closedPeak=100,closedDd,maxMargin,maxRisk;int overlap,missingActive;DateTime end;
 readonly SeedController seed;readonly XauAddonController addon;readonly CP201PortfolioSelector portfolioSelector=new();DateTime? first1000;bool earlyGraduated;
 bool EarlyAllows(string symbol)=>earlyGraduated||(EarlyPolicy.Mask&(symbol=="EURUSD"?1:symbol=="XAUUSD"?2:4))!=0;
 public object? Summary;
 public Simulation(Scenario c,Data x,Data e,Tape tx,Tape te,Data b,Dictionary<DateTime,BtcSignal> tb){bd=b;bt=tb;cfg=c;xd=x;ed=e;xt=tx;et=te;host.EnableBtc=c.Btc;host.Symbols.GetSymbol("BTCUSD").Leverage=double.Parse(Environment.GetEnvironmentVariable("RESEARCH_BTC_LEVERAGE")??"200",CultureInfo.InvariantCulture);host.Symbols.GetSymbol("BTCUSD").MarketHours.Calendar=BrokerCalendar.Open;host.EnableXau=c.Xau;host.EnableEur=c.Eur;host.EnableTrading=true;host.ExpectedAccount=host.Account.Number.ToString();host.BridgeUrl="wss://example.invalid:25345";host.BridgeToken="synthetic-only";host.PortfolioRiskPercent=c.Risk;host.FeeFactor=c.Cost;host.Account.PreciseLeverage=c.Leverage;host.Symbols.GetSymbol("XAUUSD").Leverage=c.Leverage;host.Symbols.GetSymbol("EURUSD").Leverage=c.Leverage;host.BeforeMarketFill=WaitForBroker;host.CreateEngines();host.Btc?.ReplayStart();if(c.Eur)legs.Add(new(host.Eur!,false,host));if(c.Xau)legs.Add(new(host.Xau!,true,host));seed=new(host,c.Cost,h=>{ReplaySizing.Settle(h.NetProfit);RecordV5(new(h.EntryTime,h.ClosingTime,h.SymbolName,h.NetProfit,host.Account.Balance,1,0,1,"SEED"));});addon=new(host,c.Cost,h=>{ReplaySizing.Settle(h.NetProfit);RecordV5(new(h.EntryTime,h.ClosingTime,h.SymbolName,h.NetProfit,host.Account.Balance,1,0,1,"ADDON"));});}
 void ApplyFlows(DateTime at){
  if(at.Year>lastYear){Console.Error.WriteLine("REPLAY_PROGRESS "+cfg.Name+" "+at.Year);for(int y=lastYear;y<at.Year;y++)yearBalances[y]=host.Account.Balance;lastYear=at.Year;}
  while(nextDepositYear<=2015&&new DateTime(nextDepositYear,1,1,0,0,0,DateTimeKind.Utc)<=at){
   host.Mark();double before=host.Account.Equity;if(before<=0)throw new Exception("NONPOSITIVE_NAV_AT_DEPOSIT");
   double nav=before/units;units+=50/nav;host.Account.Balance+=50;host.Mark();
   cashFlows.Add(new(new DateTime(nextDepositYear,1,1,0,0,0,DateTimeKind.Utc),50,host.Account.Balance,before,host.Account.Equity,nav));nextDepositYear++;
  }
 }
 readonly ReplayDiagnostics diagnostics=new();
 void Observe(){host.Mark();AdaptiveGrowthBrain.Observe(host.Server.TimeInUtc,host.Account.Equity,seed.GrowthEnabled);host.ResearchObserveAdmission(seed.GrowthEnabled);diagnostics.Observe(host.Server.TimeInUtc,host.Account.Balance,host.Account.Equity,host.Account.Margin,host.Positions);if(host.Account.Balance>=EarlyPolicy.Threshold&&host.Account.Equity>=EarlyPolicy.Threshold)earlyGraduated=true;if(first1000==null&&host.Account.Balance>=1000&&host.Account.Equity>=1000)first1000=host.Server.TimeInUtc;seed.Observe();if(seed.GrowthEnabled)addon.Observe();if(host.Account.Balance!=lastCash){cashEvents.Add(new{At=host.Server.TimeInUtc,Balance=host.Account.Balance});lastCash=host.Account.Balance;}closedPeak=Math.Max(closedPeak,host.Account.Balance);closedDd=Math.Max(closedDd,(closedPeak-host.Account.Balance)/closedPeak);double nav=host.Account.Equity/units;navPeak=Math.Max(navPeak,nav);navDD=Math.Max(navDD,(navPeak-nav)/navPeak);int ny=host.Server.TimeInUtc.Year;var nr=yearNavRisk.GetValueOrDefault(ny,(Peak:nav,DD:0d));nr.Peak=Math.Max(nr.Peak,nav);nr.DD=Math.Max(nr.DD,(nr.Peak-nav)/nr.Peak);yearNavRisk[ny]=nr;minimumEquity=Math.Min(minimumEquity,host.Account.Equity);int year=host.Server.TimeInUtc.Year;var yr=yearRisk.GetValueOrDefault(year,(Peak:host.Account.Equity,DD:0d));yr.Peak=Math.Max(yr.Peak,host.Account.Equity);yr.DD=Math.Max(yr.DD,yr.Peak>0?(yr.Peak-host.Account.Equity)/yr.Peak:0);yearRisk[year]=yr;peak=Math.Max(peak,host.Account.Equity);dd=Math.Max(dd,(peak-host.Account.Equity)/peak);if(host.Account.Equity>0){maxMargin=Math.Max(maxMargin,100*host.Account.Margin/host.Account.Equity);maxRisk=Math.Max(maxRisk,100*host.OpenRisk()/Math.Min(host.Account.Balance,host.Account.Equity));}}
 readonly Dictionary<long,List<HistoricalTrade>> btcGroups=new();readonly HashSet<long> btcRecorded=new();readonly List<long> pendingBtcGroups=new();
 void RecordBtc(){
  if(RP.C.BtcBatchOrders<=1){while(historyCursor<host.History.Count){var h=host.History[historyCursor++];if(h.Label.StartsWith("RZSEED|")||h.Label.StartsWith("RZADDON|")||h.SymbolName!="BTCUSD"||!btcClosed.Add(h.PositionId))continue;var entry=new DateTime(long.Parse(h.Label.Split('|')[1]),DateTimeKind.Utc);ReplaySizing.Settle(h.NetProfit);RecordV5(new(entry,host.Server.TimeInUtc,"BTCUSD",h.NetProfit,host.Account.Balance,1,0,1,bt.TryGetValue(entry,out var src)?src.Origin:"BTC_SOURCE_UNKNOWN"));}return;}
  while(historyCursor<host.History.Count){var h=host.History[historyCursor++];if(h.Label.StartsWith("RZSEED|")||h.Label.StartsWith("RZADDON|")||h.SymbolName!="BTCUSD")continue;long signal=long.Parse(h.Label.Split('|')[1]);if(!btcGroups.TryGetValue(signal,out var g)){btcGroups[signal]=g=new();pendingBtcGroups.Add(signal);}g.Add(h);}
  for(int i=0;i<pendingBtcGroups.Count;i++){
   long key=pendingBtcGroups[i];
   if(btcRecorded.Contains(key)){pendingBtcGroups.RemoveAt(i--);continue;}
   if(host.Btc?.ResearchBatchQueued==true||host.Positions.Any(p=>p.SymbolName=="BTCUSD"&&long.Parse(p.Label.Split('|')[1])==key))continue;
   btcRecorded.Add(key);var g=btcGroups[key];ReplaySizing.Settle(g.Sum(t=>t.NetProfit));RecordV5(new(new DateTime(key,DateTimeKind.Utc),g.Max(t=>t.ClosingTime),"BTCUSD",g.Sum(t=>t.NetProfit),host.Account.Balance,g.Count,0,g.Count,bt.TryGetValue(new DateTime(key,DateTimeKind.Utc),out var src)?src.Origin:"BTC_SOURCE_UNKNOWN"));
   pendingBtcGroups.RemoveAt(i--);
  }
 }

 void BtcMinute(DateTime at,Row row){foreach(var p in host.Positions.Where(p=>p.SymbolName=="BTCUSD")){var last=btcFunding.GetValueOrDefault(p.Id,ResearchAccounting.FundingStart(p));if(at>last){double fee=p.VolumeInUnits*row.Open*.0003*(at-last).TotalDays*cfg.Cost;p.Swap-=fee;host.Account.Balance-=fee;}btcFunding[p.Id]=at;}}
 void RecordV5(Trade t){trades.Add(t);EarlyRiskPolicy.Record(t.Symbol,t.Exit,t.Pnl);}
 void Record(Leg l,DateTime at){if(l.Tracked==null)return;dynamic b=l.Tracked;int accepted=((int[])b.Accepted).Sum();long ticks=((DateTime)b.AtUtc).Ticks;string label=l.Prefix+"|"+ticks+"|";if(recorded.Contains(label)){l.Tracked=null;return;}if(!host.Positions.Any(p=>p.SymbolName==l.Symbol&&p.Label.StartsWith(label,StringComparison.Ordinal))){var history=host.HistoryForBasket(l.Symbol,label).ToArray();if(history.Length==0)return;double pnl=history.Sum(h=>h.NetProfit);ReplaySizing.Settle(pnl);int children=(int)Math.Round(history.Sum(h=>h.VolumeInUnits)/(l.IsXau?1:1000));RecordV5(new((DateTime)b.AtUtc,at,l.Symbol,pnl,host.Account.Balance,children,l.EntryBalance,accepted));recorded.Add(label);closedPeak=Math.Max(closedPeak,host.Account.Balance);closedDd=Math.Max(closedDd,(closedPeak-host.Account.Balance)/closedPeak);l.Tracked=null;}}
 void Manage(Leg l,DateTime at){l.Set("_lastBridgeAck",at);l.Call("ManagePositions",at);Record(l,at);if(l.IsXau&&l.Basket!=null&&!host.Positions.Any(p=>p.SymbolName==l.Symbol)&&(string)l.Type.GetField("_status",BindingFlags.NonPublic|BindingFlags.Instance)!.GetValue(l.Context)! =="XAU_CLOSED_HISTORY_SETTLEMENT_WAIT"){
 dynamic basket=l.Basket;double expected=((int[])basket.Accepted).Sum()+((X.Checkpoint)l.State).RejectedFills.Sum(r=>r.Volume);
 double closed=host.HistoryForBasket(l.Symbol,l.Prefix+"|"+((DateTime)basket.AtUtc).Ticks+"|").Sum(p=>p.VolumeInUnits);
 if(closed>expected+1e-8)throw new Exception("SETTLEMENT_REGRESSION_OVERCOUNT");
 }if((bool)l.State.Quarantined&&errors.Count<20&&seenErrors.Add(l.Symbol+":"+(string)l.State.QuarantineReason)){Console.Error.WriteLine("SAFETY_QUARANTINE "+cfg.Name+" "+at.ToString("O")+" "+l.Symbol+" "+(string)l.State.QuarantineReason);errors.Add(new{At=at,Symbol=l.Symbol,Reason=(string)l.State.QuarantineReason});}}
 public object Run(){
  int ix=xd.Lower(new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc)),ie=ed.Lower(new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc));DateTime cutoff=new(cfg.LastYear+1,1,1,0,0,0,DateTimeKind.Utc);var signals=xt.Signals.Keys.Where(t=>cfg.Xau&&t<cutoff).Concat(et.Signals.Keys.Where(t=>cfg.Eur&&t<cutoff)).Concat(cfg.Btc?bt.Keys:Enumerable.Empty<DateTime>()).Concat(seed.SignalTimes).Concat(addon.SignalTimes).Where(t=>t.Year>=Period.StartYear).Distinct().OrderBy(t=>t).ToArray();int si=0;
  int ib=bd.Lower(new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc));
  cutoff=new[]{cutoff,xd.Rows[^1].At.AddMinutes(1),ed.Rows[^1].At.AddMinutes(1),bd.Rows[^1].At.AddMinutes(1)}.Min();
  while(ix<xd.Rows.Length||ie<ed.Rows.Length||ib<bd.Rows.Length){
   DateTime nextX=ix<xd.Rows.Length?xd.Rows[ix].At:DateTime.MaxValue,nextE=ie<ed.Rows.Length?ed.Rows[ie].At:DateTime.MaxValue;DateTime nextB=ib<bd.Rows.Length?bd.Rows[ib].At:DateTime.MaxValue;DateTime at=new[]{nextX,nextE,nextB}.Min();if(at>=cutoff)break;
   if(legs.All(l=>!l.Active)&&host.Positions.Count==0){while(si<signals.Length&&signals[si]<at)si++;if(si>=signals.Length)break;if(signals[si]>at){ix=xd.Lower(signals[si]);ie=ed.Lower(signals[si]);ib=bd.Lower(signals[si]);continue;}}
   if(at<=_lastDataAt)throw new Exception("INPUT_TIME_NOT_ADVANCING:"+at.ToString("O"));_lastDataAt=at;_inputSteps++;if(at.Year*100+at.Month!=_lastProgressMonth){_lastProgressMonth=at.Year*100+at.Month;Console.Error.WriteLine("MONTH "+cfg.Name+" "+at.ToString("yyyy-MM-dd")+" balance="+host.Account.Balance+" requests="+host.Requests+" positions="+host.Positions.Count+" ack="+legs.Sum(l=>l.Acks.Count));}
   ApplyFlows(at);bool hx=nextX==at,he=nextE==at,hb=nextB==at;Row xr=hx?xd.Rows[ix]:default,er=he?ed.Rows[ie]:default;DateTime phaseTime=_clock>at?_clock:at;SetClock(phaseTime);
   if(hx){var s=host.Symbols.GetSymbol("XAUUSD");s.Bid=Path(xr,(int)(phaseTime-at).TotalSeconds,0);s.Ask=s.Bid+xr.Spread;}
   if(he){var s=host.Symbols.GetSymbol("EURUSD");s.Bid=Path(er,(int)(phaseTime-at).TotalSeconds,0);s.Ask=s.Bid+er.Spread;}
   if(hb){AdvanceBtc(phaseTime);BtcMinute(at,bd.Rows[ib]);}
   host.Mark();AdaptiveGrowthBrain.Observe(phaseTime,host.Account.Equity,seed.GrowthEnabled);host.Btc?.Manage(phaseTime);RecordBtc();
   portfolioSelector.Advance(at,Math.Min(host.Account.Balance,host.Account.Equity),host.Positions.Count==0&&legs.All(l=>!l.Active&&l.Basket==null&&l.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&host.PortfolioReady&&host.NoForeignExposure());
  if(Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW") is {Length:>0})
   seed.SelectCaae(at,host.Positions.Count==0&&legs.All(l=>!l.Active&&l.Basket==null&&l.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&host.PortfolioReady&&host.NoForeignExposure());
   foreach(var l in legs){bool has=l.IsXau?hx:he;if(!has){if(l.Active)missingActive++;continue;}
    if(l.IsXau&&ix>0&&host.Positions.Any(p=>p.SymbolName==l.Symbol)&&xr.Roll>xd.Rows[ix-1].Roll){int days=xr.Roll-xd.Rows[ix-1].Roll;foreach(var p in host.Positions.Where(p=>p.SymbolName==l.Symbol)){double fee=p.VolumeInUnits*days*cfg.Cost;p.Swap-=fee;host.Account.Balance-=fee;}host.Mark();}
    bool researchHandoff=false;
    if(l.IsXau&&l.Basket!=null&&(!AdaptiveGrowthBrain.Enabled||AdaptiveGrowthBrain.Factor(l.Symbol,phaseTime)>0)&&ResearchXau.IsAdded((DateTime)l.Basket.AtUtc)&&ResearchXau.IsOriginal(at)&&xt.Signals.ContainsKey(at)&&phaseTime>=(DateTime)l.State.XauResumeUtc&&host.PortfolioReady&&host.NoForeignExposure()){
     var oldSig=(X.Signal)xt.Signals[at].Signal;if(oldSig.Side==1?xr.BuyOk:xr.SellOk){var entry=(DateTime)l.Basket.AtUtc;l.Call("CancelQueue");foreach(var p in host.Positions.Where(p=>p.SymbolName==l.Symbol).ToArray())if(!host.ClosePosition(p).IsSuccessful)throw new Exception("XAU_HANDOFF_CLOSE_FAILED");ResearchXau.Handoff(phaseTime,entry);researchHandoff=true;}
    }
    Manage(l,phaseTime);l.State.PeakEquity=Math.Max((double)l.State.PeakEquity,host.Account.Equity);
    if(l.IsXau&&l.Basket!=null&&ix>0){dynamic b=l.Basket!;var xc=ResearchXau.Contract(RP.X(X.FrozenContract.Xau),(DateTime)b.AtUtc);var prior=xd.Rows[ix-1];double distance=Math.Abs((double)b.Entry-(double)b.Stop);double extreme=(int)b.Side==1?prior.Low+xr.Spread:prior.High;b.MaxDepthPrevious=Math.Max((double)b.MaxDepthPrevious,(int)b.Side*((double)b.Entry-extreme)/distance);var s=host.Symbols.GetSymbol(l.Symbol);double fill=((int)b.Side==1?s.Ask:s.Bid)+(int)b.Side*.10;var ca=X.FrozenCore.Floor(at,5);if(host.Positions.Any(p=>p.SymbolName==l.Symbol)&&(int)b.QueueStage<0&&(int)b.NextStage<xc.Stages&&at<=((DateTime)b.AtUtc).AddMinutes(xc.AddMinutes)&&xt.Confirmations.GetValueOrDefault(ca)==(int)b.Side&&ca!=(DateTime)b.LastConfirmationUtc&&(double)b.MaxDepthPrevious>=xc.Depths[(int)b.NextStage]&&(int)b.Side*((double)b.Entry-fill)>=.05*distance){b.LastConfirmationUtc=ca;l.Call("QueueStage",(int)b.NextStage,fill);}}
    l.State.LastBarUtc=at.AddMinutes(-1);l.Call("Changed");var tape=l.IsXau?xt:et;
    SignalPoint? point=null;bool hasSignal=tape.Signals.TryGetValue(at,out point);
    if(hasSignal){var signalTime=l.IsXau?((X.Signal)point!.Signal).AtUtc:((E.Signal)point!.Signal).AtUtc;if(signalTime>phaseTime)throw new Exception("FUTURE_SIGNAL_READ");}
    bool originalGrowth=portfolioSelector.Mode=="X"?l.IsXau:portfolioSelector.Mode=="M"?EarlyAllows(l.Symbol):seed.GrowthEnabled&&EarlyAllows(l.Symbol);
    bool additionalGrowth=!portfolioSelector.Enabled&&!originalGrowth&&AdaptiveGrowthBrain.HybridEnabled&&hasSignal&&host.Positions.Count==0&&legs.All(k=>!k.Active&&k.Basket==null&&k.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&
      (l.IsXau?AdaptiveGrowthBrain.TriplePilot&&AdaptiveGrowthBrain.HybridOpportunity(l.Symbol,at,((X.Signal)point!.Signal).Side,((X.Signal)point!.Signal).Origin,Math.Min(host.Account.Balance,host.Account.Equity)):
      EarlyAllows(l.Symbol)&&AdaptiveGrowthBrain.HybridOpportunity(l.Symbol,at,((E.Signal)point!.Signal).Side,((E.Signal)point!.Signal).AsiaExtra?"ASIA":"CORE",Math.Min(host.Account.Balance,host.Account.Equity)));
    if((originalGrowth||additionalGrowth)&&l.Basket==null&&hasSignal&&host.PortfolioReady&&host.NoForeignExposure()&&(at>(DateTime)l.State.LastRealExitUtc||researchHandoff)&&at>(DateTime)l.State.LastSignalUtc){
      if(l.IsXau){var sig=(X.Signal)point.Signal;if(!(sig.Side==1?xr.BuyOk:xr.SellOk))continue;MacroDirection.UpdateScope(host.SeedAcknowledgedPeak,phaseTime);if(MacroDirection.Enabled&&MacroDirection.Point(at)==null)continue;l.Set("_snapshot",cfg.Name=="STRICT_NO_MACRO"?null!:new X.ExternalSnapshot{ProducedUtc=at,CoverageFromUtc=at.AddMinutes(-30),CoverageToUtc=at.AddMinutes(495),ForexFactoryOk=true,BlsOk=true,Dgs10=MacroDirection.Enabled?new(){Delta=MacroDirection.Point(at)!.Us10Delta1,AvailableUtc=MacroDirection.Point(at)!.AvailableUtc}:new(){Delta=-sig.Side,AvailableUtc=at},Dfii10=MacroDirection.Enabled?new(){Delta=MacroDirection.Point(at)!.RealDelta1,AvailableUtc=MacroDirection.Point(at)!.AvailableUtc}:new(){Delta=-sig.Side,AvailableUtc=at}});}
      else{l.State.Eur.Fast=point.Fast;l.State.Eur.Slow=point.Slow;}
      if(!AdaptiveGrowthBrain.DonorAllow(l.Symbol,at,l.IsXau?((X.Signal)point!.Signal).Side:((E.Signal)point!.Signal).Side,"G")||!AdaptiveGrowthBrain.Allow(l.Symbol,phaseTime))continue;
      l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);if(l.Basket!=null)l.Tracked=l.Basket;
    }
   }
   seed.Manage(host.Server.TimeInUtc);if(portfolioSelector.Mode=="I"&&((!AdaptiveGrowthBrain.HybridEnabled&&Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")!="1")||(legs.All(l=>l.Basket==null&&l.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true)))seed.Enter(at);if(seed.GrowthEnabled){addon.Manage(host.Server.TimeInUtc);if(!seed.Active&&legs.All(l=>l.Basket==null&&l.Acks.Count==0)&&host.Btc?.ResearchBatchQueued!=true)addon.Enter(at);}
   if((portfolioSelector.Mode=="M"||portfolioSelector.Mode=="I"&&seed.GrowthEnabled)&&!seed.Active&&EarlyAllows("BTCUSD")&&hb&&cfg.Btc&&bt.TryGetValue(at,out var bs)&&BtcResearchFilter.Allow(bs)&&AdaptiveGrowthBrain.DonorAllow("BTCUSD",at,bs.Side,"G")&&AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc))host.Btc?.Enter(bs,host.Server.TimeInUtc);RecordBtc();
   Observe();if(host.Positions.Any(p=>p.SymbolName=="XAUUSD")&&host.Positions.Any(p=>p.SymbolName=="EURUSD"))overlap++;
   int xside=host.Xau==null?1:(int)(legs.First(l=>l.IsXau).Basket?.Side??1),eside=host.Eur==null?1:(int)(legs.First(l=>!l.IsXau).Basket?.Side??1);
   if(legs.Any(l=>l.Active)||host.Positions.Count!=0)for(int sec=0;sec<60;sec=NextSecond(at,sec,xr,er,hx,he,hb)){
    var time=at.AddSeconds(sec);if(time<_clock)continue;SetClock(time);SyntheticSeconds++;bool waiting=legs.Any(l=>l.Acks.Count>0);double oldX=host.Symbols.GetSymbol("XAUUSD").Bid,oldE=host.Symbols.GetSymbol("EURUSD").Bid;if(waiting)AckWaitingSeconds++;
    if(hx){var s=host.Symbols.GetSymbol("XAUUSD");s.Bid=Path(xr,sec,xside);s.Ask=s.Bid+xr.Spread;}
    if(he){var s=host.Symbols.GetSymbol("EURUSD");s.Bid=Path(er,sec,eside);s.Ask=s.Bid+er.Spread;}
    if(waiting&&(oldX!=host.Symbols.GetSymbol("XAUUSD").Bid||oldE!=host.Symbols.GetSymbol("EURUSD").Bid))MovingQuotesWhileAckPending++;
    if(hb)AdvanceBtc(time);host.Btc?.Manage(time);RecordBtc();
    if(Fast&&sec!=0&&sec!=20&&sec!=40&&sec!=59&&!Transition(time,hx,he))continue;
    Observe();foreach(var position in host.Positions.ToArray()){if(position.SymbolName=="BTCUSD"?!hb:position.SymbolName=="XAUUSD"?!hx:!he)continue;var s=host.Symbols.GetSymbol(position.SymbolName);int sign=position.TradeType==TradeType.Buy?1:-1;double exit=sign==1?s.Bid:s.Ask;if(sign*(exit-position.StopLoss!.Value)<=0||sign*(exit-position.TakeProfit!.Value)>=0)host.ClosePosition(position);}
    foreach(var l in legs){if(l.IsXau?!hx:!he)continue;time=host.Server.TimeInUtc;Manage(l,time);dynamic? b=l.Basket;if(!l.IsXau&&b!=null&&(int)b.QueueStage<0&&(int)b.NextStage<E.F0245Policy.Contract.Stages&&host.Positions.Any(p=>p.SymbolName==l.Symbol)&&time<=((DateTime)b.AtUtc).AddMinutes(E.F0245Policy.Contract.AddMinutes)){var s=host.Symbols.GetSymbol(l.Symbol);double quote=(int)b.Side==1?s.Ask:s.Bid;double depth=(int)b.Side*((double)b.Entry-quote)/Math.Abs((double)b.Entry-(double)b.Stop);if(depth>=E.F0245Policy.Contract.Depths[(int)b.NextStage])l.Call("QueueStage",(int)b.NextStage,quote);}
      l.Call("ProcessQueue",time);time=host.Server.TimeInUtc;l.Call("Persist");l.Pump(time,cfg.Delay);if(l.Basket!=null)l.Tracked=l.Basket;Record(l,time);
    }
    RecordBtc();seed.Manage(host.Server.TimeInUtc);if(seed.GrowthEnabled)addon.Manage(host.Server.TimeInUtc);Observe();if(legs.All(l=>!l.Active)&&host.Positions.Count==0)break;
   }
   foreach(var l in legs)if(!l.Active)l.Set("_persistedRevision",(long)l.State.Revision);
   RecordBtc();if(at.Minute==0)curve.Add(new{At=at,Equity=host.Account.Equity,Balance=host.Account.Balance,Peak=peak,DD=dd*100});end=at.AddMinutes(1);if(hx)ix++;if(he)ie++;if(hb)ib++;
  }
  int terminalForcedCloses=0;
  // Explicit annual-reset liquidation at final simulated quote, including closing fees.
  foreach(var l in legs)l.Call("CancelQueue");
  if(host.Btc!=null)typeof(BtcEngine).GetMethod("CancelResearchQueue",BindingFlags.Instance|BindingFlags.NonPublic)!.Invoke(host.Btc,null);
  foreach(var p in host.Positions.ToArray()){if(!host.ClosePosition(p).IsSuccessful)throw new Exception("ANNUAL_LIQUIDATION_FAILED");terminalForcedCloses++;}
  RecordBtc();seed.Manage(_clock);if(seed.GrowthEnabled)addon.Manage(_clock);foreach(var l in legs){Record(l,_clock);Manage(l,_clock);}Observe();
  for(int y=lastYear;y<=cfg.LastYear;y++)yearBalances[y]=host.Account.Balance;double gain=trades.Sum(t=>Math.Max(0,t.Pnl)),loss=trades.Sum(t=>Math.Max(0,-t.Pnl));var annual=new List<object>();double previous=100;for(int year=Period.StartYear;year<=cfg.LastYear;year++){var closed=trades.Where(t=>t.Exit.Year==year).ToList();double balance=yearBalances[year],deposits=cashFlows.Where(f=>f.At.Year==year).Sum(f=>f.Amount);annual.Add(new{Year=year,AnnualEquityDDPct=100*yearRisk.GetValueOrDefault(year).DD,AnnualNavDDPct=100*yearNavRisk.GetValueOrDefault(year).DD,Start=previous,Deposits=deposits,TradingPnl=balance-previous-deposits,End=balance,ReturnOnOpeningPlusDepositsPct=100*(balance/(previous+deposits)-1),Baskets=closed.Count,XauBaskets=closed.Count(t=>t.Symbol=="XAUUSD"),EurBaskets=closed.Count(t=>t.Symbol=="EURUSD")});previous=balance;}
  if(Math.Abs(100+cashFlows.Sum(f=>f.Amount)+trades.Sum(t=>t.Pnl)+host.Positions.Sum(p=>p.Commissions+p.Swap)-host.Account.Balance)>Math.Max(1e-6,Math.Abs(host.Account.Balance)*1e-10))throw new Exception("LEDGER_CASH_CONSERVATION");
  Summary=new{cfg,TerminalForcedCloses=terminalForcedCloses,AccountingBlock=legs.Any(l=>l.AccountingBlocked),BtcFridayCloseHourUTC=BrokerCalendar.CloseHour,HistoricalBrokerSessionCertified=false,BtcWeekendBarsFiltered=false,BtcIndicatorSource="Bitstamp OHLC all seven days",NativeSevenDayFeedIntegrated=true,NativeBridgeIOExercisedInReplay=false,NativeBridgeProtocolTestedSeparately=true,SyntheticReliableHeartbeats=true,BrokerEntryDelaySeconds=Environment.GetEnvironmentVariable("RESEARCH_NEXT_M1")=="1"?-1:2,DelayPolicy=Environment.GetEnvironmentVariable("RESEARCH_NEXT_M1")=="1"?"broker fills at next M1 open for each market request; ACK remains 2 seconds":"broker 2 seconds",SpreadStressMultiplier=1,BtcLeverage=host.Symbols.GetSymbol("BTCUSD").Leverage,BrokerRequestsWithDelay,BrokerMarketEvents,ClockMonotonic=true,SyntheticSeconds,AckWaitingSeconds,MovingQuotesWhileAckPending,PathDependsOnPosition=false,RealTicks=false,MacroVintageCertified=false,BtcBuyFilterRejected=BtcResearchFilter.BuyRejected,BtcSellFilterRejected=BtcResearchFilter.SellRejected,EarlyGrowthMask=EarlyPolicy.Mask,EarlyGrowthThreshold=EarlyPolicy.Threshold,EarlyGrowthCompleted=earlyGraduated,FirstBalanceEquity1000=first1000,EndingBalance=host.Account.Balance,TotalContributions=100+cashFlows.Sum(f=>f.Amount),TradingPnl=host.Account.Balance-100-cashFlows.Sum(f=>f.Amount),CashFlowAdjustedMaxDDPct=100*navDD,EndingNav=host.Account.Equity/units,MinimumEquity=minimumEquity,MaxEquityDDPct=100*dd,MaxClosedDDPct=100*closedDd,PF=loss>0?gain/loss:0,Baskets=trades.Count,AcceptedBaskets=trades.Count(t=>t.AcceptedChildren>0),RejectedFillBaskets=trades.Count(t=>t.AcceptedChildren==0),XauBaskets=trades.Count(t=>t.Symbol=="XAUUSD"),EurBaskets=trades.Count(t=>t.Symbol=="EURUSD"),BtcBaskets=trades.Count(t=>t.Symbol=="BTCUSD"),BtcBuys=host.History.Count(t=>t.SymbolName=="BTCUSD"&&t.TradeType==TradeType.Buy),BtcSells=host.History.Count(t=>t.SymbolName=="BTCUSD"&&t.TradeType==TradeType.Sell),EndingEquity=host.Account.Equity,OpenPositions=host.Positions.Count,ActualCutoff=cutoff,PortfolioBudgetBlocks=host.PortfolioBudgetBlocks,MaxObservedMarginPct=maxMargin,MaxObservedOpenRiskPct=maxRisk,OverlapMinutes=overlap,MissingActiveInstrumentMinutes=missingActive,Orders=host.Requests,Quarantined=legs.Any(l=>(bool)l.State.Quarantined),ErrorCount=errors.Count};
  return new{Diagnostics=diagnostics.Result(),ResearchAdmissionAudit=host.ResearchAdmissionAudit(),AddonAudit=addon.Audit(),PortfolioSelectorAudit=portfolioSelector.Audit(),HybridAudit=AdaptiveGrowthBrain.HybridAudit(),SeedAudit=seed.Audit(),AdaptiveAudit=ReplaySizing.Audit(),BtcResearchStatus=new{Faulted=host.Btc?.ResearchFaulted??false,QueuedAtEnd=host.Btc?.ResearchBatchQueued??false,ExitPendingAtEnd=host.Btc?.ResearchExitPending??false},Summary,CashLedger=cashEvents,EquityCurve=curve,CashFlows=cashFlows,Annual=annual,Monthly=trades.GroupBy(t=>t.Exit.ToString("yyyy-MM")).Select(g=>new{Month=g.Key,Baskets=g.Count(),NetPnl=g.Sum(t=>t.Pnl),BalanceAfter=g.Last().BalanceAfter}),MacroAudit=MacroDirection.Audit(),OrderLedger=host.History.Select(h=>new{h.EntryTime,h.ClosingTime,h.SymbolName,h.Label,Side=h.TradeType.ToString(),h.EntryPrice,h.ExitPrice,h.VolumeInUnits,h.GrossProfit,h.Commissions,h.Swap,h.NetProfit}),Ledger=trades,ActualOrderMonthly=host.History.GroupBy(h=>new{Month=h.EntryTime.ToString("yyyy-MM"),Symbol=h.SymbolName}).Select(g=>new{g.Key.Month,g.Key.Symbol,FilledOrders=g.Count(),Volume=g.Sum(h=>h.VolumeInUnits)}),TraceAudit=new{BrokerHistoryCount=host.History.Count,CashEvents=cashEvents.Count,CurvePoints=curve.Count},Open=host.Positions,Errors=errors};
 }
 bool Transition(DateTime time,bool hx,bool he){

  foreach(var p in host.Positions){if(p.SymbolName!="BTCUSD"&&(p.SymbolName=="XAUUSD"?!hx:!he))continue;var s=host.Symbols.GetSymbol(p.SymbolName);int sign=p.TradeType==TradeType.Buy?1:-1;double exit=sign==1?s.Bid:s.Ask;if(sign*(exit-p.StopLoss!.Value)<=0||sign*(exit-p.TakeProfit!.Value)>=0)return true;}
  foreach(var l in legs){if(l.IsXau?!hx:!he)continue;dynamic? b=l.Basket;if(l.Acks.Count>0)return true;if(b==null)continue;if((int)b.QueueStage>=0||(string)l.State.PendingLabel!=""||time>=((DateTime)b.ExitUtc))return true;
   if(!l.IsXau&&host.Positions.Any(p=>p.SymbolName==l.Symbol)){var s=host.Symbols.GetSymbol(l.Symbol);double quote=(int)b.Side==1?s.Ask:s.Bid,exit=(int)b.Side==1?s.Bid:s.Ask;
    if(!(bool)b.BreakEvenArmed&&(int)b.Side*(exit-(double)b.Entry)>=RP.C.EurBE*(double)b.OriginalDistance)return true;
    int stage=(int)b.NextStage;if(stage<E.F0245Policy.Contract.Stages&&time<=((DateTime)b.AtUtc).AddMinutes(E.F0245Policy.Contract.AddMinutes)&&(int)b.Side*((double)b.Entry-quote)/Math.Abs((double)b.Entry-(double)b.Stop)>=E.F0245Policy.Contract.Depths[stage])return true;
   }
  }return false;
 }

 int NextSecond(DateTime minute,int previous,Row xr,Row er,bool hx,bool he,bool hb){
  int clock=(int)(_clock-minute).TotalSeconds;if(clock>previous)return Math.Min(clock,60);
  int first=previous+1;if(first>=60)return 60;
  if(host.Btc?.ResearchBatchQueued==true)return first;
  if(legs.Any(l=>l.Acks.Count>0||l.Basket!=null&&((int)l.Basket.QueueStage>=0||(string)l.State.PendingLabel!="")))return first;
  int bound=previous<20?20:previous<40?40:59;if(bound<first) return first;
  bool Crossed(int sec){
   double xb=0,eb=0,bb=0,bs=0;bool xReady=false,eReady=false,bReady=false,bAvailable=false;
   foreach(var p in host.Positions){
    if(p.SymbolName=="XAUUSD"&&!hx||p.SymbolName=="EURUSD"&&!he||p.SymbolName=="BTCUSD"&&!hb)continue;
    double bid,spread;
    if(p.SymbolName=="BTCUSD"){
      if(!bReady){bReady=true;int k=bd.Lower(minute);bAvailable=k<bd.Rows.Length&&bd.Rows[k].At==minute&&BrokerCalendar.Open(minute.AddSeconds(sec));if(bAvailable){bb=Path(bd.Rows[k],sec,0);bs=bb*.0005;}}
      if(!bAvailable)continue;bid=bb;spread=bs;
    }else if(p.SymbolName=="XAUUSD"){if(!xReady){xb=Path(xr,sec,0);xReady=true;}bid=xb;spread=xr.Spread;}
    else{if(!eReady){eb=Path(er,sec,0);eReady=true;}bid=eb;spread=er.Spread;}
    int side=p.TradeType==TradeType.Buy?1:-1;double exit=bid+(side<0?spread:0);
    if(side*(exit-p.StopLoss!.Value)<=0||side*(exit-p.TakeProfit!.Value)>=0)return true;
   }
   foreach(var l in legs){if(l.IsXau?!hx:!he)continue;dynamic? b=l.Basket;if(b==null)continue;
    if(minute.AddSeconds(sec)>=((DateTime)b.ExitUtc))return true;
    if(!l.IsXau&&host.Positions.Any(p=>p.SymbolName==l.Symbol)){
     double bid=Path(er,sec,0),quote=bid+((int)b.Side==1?er.Spread:0),exit=bid+((int)b.Side==-1?er.Spread:0);
     if(!(bool)b.BreakEvenArmed&&(int)b.Side*(exit-(double)b.Entry)>=RP.C.EurBE*(double)b.OriginalDistance)return true;
     int stage=(int)b.NextStage;
     if(stage<E.F0245Policy.Contract.Stages&&minute.AddSeconds(sec)<=((DateTime)b.AtUtc).AddMinutes(E.F0245Policy.Contract.AddMinutes)&&(int)b.Side*((double)b.Entry-quote)/Math.Abs((double)b.Entry-(double)b.Stop)>=E.F0245Policy.Contract.Depths[stage])return true;
    }
   }return false;
  }
  if(Crossed(first))return first;if(!Crossed(bound))return bound;
  int lo=first,hi=bound;while(lo<hi){int mid=lo+(hi-lo)/2;if(Crossed(mid))hi=mid;else lo=mid+1;}return lo;
 }

 void SetClock(DateTime t){if(t<_clock)throw new Exception("SIMULATION_CLOCK_REWIND");_clock=t;host.Server.TimeInUtc=t;foreach(var l in legs)l.Set("_lastBridgeAck",t);}
 void WaitForBroker(){BrokerRequestsWithDelay++;int delay=Environment.GetEnvironmentVariable("RESEARCH_NEXT_M1")=="1"?60-_clock.Second:2;for(int step=0;step<delay;step++){var time=_clock.AddSeconds(1);SetClock(time);AdvanceQuote(xd,"XAUUSD",time);AdvanceQuote(ed,"EURUSD",time);AdvanceBtc(time);BrokerMarketEvents++;host.Mark();foreach(var pos in host.Positions.ToArray()){var sym=host.Symbols.GetSymbol(pos.SymbolName);int side=pos.TradeType==TradeType.Buy?1:-1;double price=side==1?sym.Bid:sym.Ask;if(side*(price-pos.StopLoss!.Value)<=0||side*(price-pos.TakeProfit!.Value)>=0)host.ClosePosition(pos);}Observe();}}
 void AdvanceQuote(Data d,string symbol,DateTime time){var minute=new DateTime(time.Year,time.Month,time.Day,time.Hour,time.Minute,0,DateTimeKind.Utc);int i=d.Lower(minute);if(i>=d.Rows.Length||d.Rows[i].At!=minute)return;var row=d.Rows[i];var sym=host.Symbols.GetSymbol(symbol);sym.Bid=Path(row,time.Second,0);sym.Ask=sym.Bid+row.Spread;}
 void AdvanceBtc(DateTime time){var minute=new DateTime(time.Year,time.Month,time.Day,time.Hour,time.Minute,0,DateTimeKind.Utc);int i=bd.Lower(minute);if(i>=bd.Rows.Length||bd.Rows[i].At!=minute||!BrokerCalendar.Open(time))return;var row=bd.Rows[i];var sym=host.Symbols.GetSymbol("BTCUSD");sym.Bid=Path(row,time.Second,0);sym.Ask=sym.Bid*1.0005;}
 double Path(Row r,int sec,int side){ulong key=unchecked((ulong)r.At.Ticks/600000000UL);key^=key>>17;key*=0xed5ad4bbUL;bool lowFirst=((key^(cfg.Adverse?0UL:1UL))&1)==0;double first=lowFirst?r.Low:r.High,second=lowFirst?r.High:r.Low;return sec<=20?r.Open+(first-r.Open)*sec/20d:sec<=40?first+(second-first)*(sec-20)/20d:second+(r.Close-second)*(sec-40)/19d;}
}
record Trade(DateTime Entry,DateTime Exit,string Symbol,double Pnl,double BalanceAfter,int Children,double ReferenceBalance,int AcceptedChildren,string Origin="GUARD47");

record CashFlow(DateTime At,double Amount,double BalanceAfter,double EquityBefore,double EquityAfter,double NavAtDeposit);
static class Period {public static int StartYear=2012;}

record CacheSignal(DateTime At,int Side,double Distance,double Atr,double Anchor,double Fast,double Slow,bool AsiaExtra=false);
record CacheTape(CacheSignal[] Signals,Dictionary<DateTime,int> Confirmations);
static class TapeCache{
 public static Tape LoadOrBuild(string path,bool xau,Func<Tape> factory){
  if(File.Exists(path)){var a=JsonSerializer.Deserialize<CacheTape>(File.ReadAllText(path))!;return new(a.Signals.ToDictionary(s=>s.At,s=>new SignalPoint(xau?(object)new X.Signal(s.At,s.Side,s.Distance,s.Atr,s.Anchor):new E.Signal(s.At,s.Side,s.Distance,s.Atr,s.Anchor,s.AsiaExtra),s.Fast,s.Slow)),a.Confirmations);}
  var tape=factory();var signals=tape.Signals.Select(pair=>{if(xau){var s=(X.Signal)pair.Value.Signal;return new CacheSignal(s.AtUtc,s.Side,s.Distance,s.Atr,s.Anchor,pair.Value.Fast,pair.Value.Slow);}else{var s=(E.Signal)pair.Value.Signal;return new CacheSignal(s.AtUtc,s.Side,s.Distance,s.Atr,s.Anchor,pair.Value.Fast,pair.Value.Slow,s.AsiaExtra);}}).ToArray();File.WriteAllText(path,JsonSerializer.Serialize(new CacheTape(signals,tape.Confirmations)));return tape;
 }
}

static class BrokerCalendar {public static int CloseHour=22;public static bool Open(DateTime t)=>Environment.GetEnvironmentVariable("BTC_SEVEN_DAY")=="1"||t.DayOfWeek!=DayOfWeek.Saturday&&t.DayOfWeek!=DayOfWeek.Sunday&&(t.DayOfWeek!=DayOfWeek.Friday||t.Hour<CloseHour);}
