using System;
using System.Collections.Generic;
using System.Text.Json;
using cAlgo.API;
using cAlgo.API.Internals;
using Rizan.Adaptive;
namespace Rizan.Adaptive.CBot;

// V0.2 FOUNDATION. One instance observes EUR and XAU; no actual order API calls.
[Robot(TimeZone=TimeZones.UTC,AccessRights=AccessRights.None)]
public sealed class RizanAdaptiveFoundation:Robot {
 [Parameter("Staging WSS URL",DefaultValue="")]public string BridgeUrl{get;set;}="";
 [Parameter("Staging token",DefaultValue="")]public string BridgeToken{get;set;}="";
 [Parameter("EUR Broker Symbol",DefaultValue="EURUSD")]public string EurBrokerSymbol{get;set;}="EURUSD";
 [Parameter("XAU Broker Symbol",DefaultValue="XAUUSD")]public string XauBrokerSymbol{get;set;}="XAUUSD";
 sealed class Feed {
  public readonly string Key;public readonly Symbol Symbol;public readonly Bars Bars;public readonly M10Sweep Sweep;
  public readonly Module9? Asia;public readonly SlowLiquidity[] Slow;
  public Action<BarsTickEventArgs>? Handler;public long Last=long.MinValue;public DateTime LastTick;public bool Fault;
  public Feed(string key,Symbol s,Bars b){Key=key;Symbol=s;Bars=b;bool gold=key=="XAUUSD";Sweep=new M10Sweep(gold);Asia=gold?null:new Module9();Slow=gold?new[]{new SlowLiquidity(4)}:new[]{new SlowLiquidity(2),new SlowLiquidity(3)};}
 }
 readonly List<Feed> feeds=new();readonly MultiShadowBank shadow=new();FoundationBridge? bridge;DateTime reportAt;bool stopped;
 static long MinuteAt(DateTime t)=>new DateTimeOffset(DateTime.SpecifyKind(t,DateTimeKind.Utc)).ToUnixTimeSeconds()/60;
 static long MsAt(DateTime t)=>new DateTimeOffset(DateTime.SpecifyKind(t,DateTimeKind.Utc)).ToUnixTimeMilliseconds();
 protected override void OnStart(){
  try{
   if(EurBrokerSymbol==XauBrokerSymbol)throw new ArgumentException("DUPLICATE_SYMBOL");
   foreach(var x in new[]{("EURUSD",EurBrokerSymbol),("XAUUSD",XauBrokerSymbol)}){
    var sym=Symbols.GetSymbol(x.Item2)??throw new ArgumentException("SYMBOL_NOT_FOUND");
    var bars=MarketData.GetBars(TimeFrame.Minute,x.Item2);var f=new Feed(x.Item1,sym,bars);
    for(int i=0;i<40&&bars.Count<60000;i++)if(bars.LoadMoreHistory()==0)break;
    if(bars.Count<20000)throw new Exception("INSUFFICIENT_WARMUP_"+x.Item1);
    Consume(f,false);feeds.Add(f);
    f.Handler=_=>OnFeedTick(f);f.Bars.Tick+=f.Handler;
   }
   if(!string.IsNullOrWhiteSpace(BridgeUrl))bridge=new FoundationBridge(this,BridgeUrl,BridgeToken);
   Print("RZAD1 V0.2 SHADOW_ONLY EUR_XAU 7 modules");Timer.Start(1);
  }catch(Exception e){Print("FOUNDATION_START_FAULT {0}",e.GetType().Name);Stop();}
 }
 void OnFeedTick(Feed f){
  if(stopped||f.Fault)return;
  try{var now=Server.TimeInUtc;f.LastTick=now;shadow.Mark(f.Key,MsAt(now),f.Symbol.Bid,f.Symbol.Ask);Consume(f,true);}
  catch(Exception e){f.Fault=true;Print("FOUNDATION_FEED_FAULT {0} {1}",f.Key,e.GetType().Name);}
 }
 void Consume(Feed f,bool realtime){
  var bars=f.Bars;if(bars.Count<2)return;
  int from=bars.Count-2;while(from>0&&MinuteAt(bars.OpenTimes[from-1])>f.Last)from--;
  for(int i=from;i<bars.Count-1;i++){
   long t=MinuteAt(bars.OpenTimes[i]);if(t<=f.Last)continue;long next=MinuteAt(bars.OpenTimes[i+1]);
   var minute=new Minute(t,bars.OpenPrices[i],bars.HighPrices[i],bars.LowPrices[i],bars.ClosePrices[i]);
   void Handle(SeedSignal? result){if(realtime&&i==bars.Count-2&&result is SeedSignal q)shadow.TryOpen(f.Key,q,MsAt(Server.TimeInUtc),f.Symbol.Bid,f.Symbol.Ask);}
   Handle(f.Sweep.PushClosed(minute,next));foreach(var m in f.Slow)Handle(m.PushClosed(minute,next));if(f.Asia!=null)Handle(f.Asia.PushClosed(minute,next));f.Last=t;
  }
 }
 protected override void OnTimer(){
  var now=Server.TimeInUtc;bridge?.Tick(now);if(now<reportAt)return;reportAt=now.AddSeconds(10);
  var health=feeds.ConvertAll(f=>new{Symbol=f.Key,LastBarMinute=f.Last,TickAgeSec=f.LastTick==default?-1:(now-f.LastTick).TotalSeconds,Fault=f.Fault});
  string status=JsonSerializer.Serialize(new{Mode="SHADOW_ONLY",Version="0.2",Feeds=health,Modules=shadow.Status(),Module1Missing=true,ActualOrders=false,StateRecovery="TELEMETRY_ONLY"});
  bridge?.Report(status);Print("RZAD1 {0} bridge={1}",status,bridge?.Healthy(now)==true?"READY":"OFFLINE");
 }
 protected override void OnStop(){stopped=true;Timer.Stop();foreach(var f in feeds)if(f.Handler!=null)f.Bars.Tick-=f.Handler;bridge?.Dispose();}
}
