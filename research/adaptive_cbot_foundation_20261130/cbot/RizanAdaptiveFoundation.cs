using System;
using System.Text.Json;
using cAlgo.API;
using Rizan.Adaptive;
namespace Rizan.Adaptive.CBot;

// FOUNDATION ONLY. No trade execution calls, no live order authority.
// Attach to EURUSD M1. The full adaptive bank is not yet integrated.
[Robot(TimeZone=TimeZones.UTC,AccessRights=AccessRights.None)]
public sealed class RizanAdaptiveFoundation:Robot {
 [Parameter("Staging WSS URL",DefaultValue="")]public string BridgeUrl{get;set;}="";
 [Parameter("Staging token",DefaultValue="")]public string BridgeToken{get;set;}="";
 readonly Module9 model=new();readonly ShadowBook shadow=new();
 FoundationBridge? bridge;
 long last=long.MinValue,signals=0;DateTime reportAt;
 static long MinuteAt(DateTime t)=>new DateTimeOffset(DateTime.SpecifyKind(t,DateTimeKind.Utc)).ToUnixTimeSeconds()/60;
 static long SecondAt(DateTime t)=>new DateTimeOffset(DateTime.SpecifyKind(t,DateTimeKind.Utc)).ToUnixTimeSeconds();
 protected override void OnStart(){
  if(!SymbolName.Equals("EURUSD",StringComparison.OrdinalIgnoreCase)||TimeFrame!=TimeFrame.Minute){Print("FOUNDATION_REQUIRES_EURUSD_M1");Stop();return;}
  for(int i=0;i<40&&Bars.Count<40000;i++){if(Bars.LoadMoreHistory()==0)break;}
  // Historical bars warm indicators only; no retrospective shadow entry.
  Consume(false);Print("FOUNDATION_SHADOW_ONLY warmed H4={0}",model.H4Bars);
  if(!string.IsNullOrWhiteSpace(BridgeUrl))bridge=new FoundationBridge(this,BridgeUrl,BridgeToken);
  Timer.Start(1);
 }
 void Consume(bool realtime){
  if(Bars.Count<2)return;
  // Index search from end, bounded by loaded history. Closed bars only.
  int from=Bars.Count-2;
  while(from>0&&MinuteAt(Bars.OpenTimes[from-1])>last)from--;
  for(int i=from;i<Bars.Count-1;i++){
   long t=MinuteAt(Bars.OpenTimes[i]);if(t<=last)continue;
   long next=MinuteAt(Bars.OpenTimes[i+1]);
   var s=model.PushClosed(new Minute(t,Bars.OpenPrices[i],Bars.HighPrices[i],Bars.LowPrices[i],Bars.ClosePrices[i]),next);last=t;
   if(realtime&&i==Bars.Count-2&&s is SeedSignal q){signals++;shadow.TryOpen(q,SecondAt(Server.TimeInUtc),Symbol.Bid,Symbol.Ask);}
  }
 }
 protected override void OnTick(){shadow.Mark(SecondAt(Server.TimeInUtc),Symbol.Bid,Symbol.Ask);Consume(true);}
 protected override void OnTimer(){
  var now=Server.TimeInUtc;bridge?.Tick(now);
  if(now<reportAt)return;reportAt=now.AddSeconds(10);
  string status=JsonSerializer.Serialize(new{Mode="SHADOW_ONLY",Regime=model.Regime,Signals=signals,Closed=shadow.ClosedTotal,Pending=shadow.Pending,SampleCount=shadow.Count,Expectancy=shadow.Expectancy,ProfitFactor=shadow.ProfitFactor,Admission=shadow.Admission,H4Bars=model.H4Bars,LastBarMinute=last});
  bridge?.Report(status);
  Print("RZAD1 {0} bridge={1}",status,bridge?.Healthy(now)==true?"READY":"OFFLINE");
 }
 protected override void OnStop(){Timer.Stop();bridge?.Dispose();}
}
