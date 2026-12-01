using cAlgo.API;
using System;
using System.Linq;
using System.Text.Json;
using System.Collections.Generic;
namespace Rizan.Research;
// Read-only. No trading methods, no network, no writes to account or bot state.
[Robot(TimeZone=TimeZones.UTC,AccessRights=AccessRights.None)]
public sealed class RizanCapacityInspector:Robot{
 [Parameter("Symbols",DefaultValue="XAUUSD,EURUSD,BTCUSD")] public string Instruments {get;set;}="XAUUSD,EURUSD,BTCUSD";
 [Parameter("Include balance/equity",DefaultValue=false)] public bool IncludeMoney {get;set;}
 protected override void OnStart(){
  var rows=new List<object>();
  foreach(var name in Instruments.Split(',').Select(x=>x.Trim()).Where(x=>x.Length>0).Distinct(StringComparer.Ordinal)){
   try{
    var s=Symbols.GetSymbol(name);
    if(s==null){rows.Add(new{symbol=name,error="SYMBOL_NOT_AVAILABLE"});continue;}
    var min=s.VolumeInUnitsMin;var max=s.VolumeInUnitsMax;var step=s.VolumeInUnitsStep;
    var sample=new[]{min,Math.Min(max,min*10),Math.Min(max,min*100),max}.Distinct().Where(v=>v>0&&double.IsFinite(v)).Select(v=>{
      double units=s.NormalizeVolumeInUnits(v,RoundingMode.Down);
      double buy=s.GetEstimatedMargin(TradeType.Buy,units),sell=s.GetEstimatedMargin(TradeType.Sell,units);
      return new{units,buyMargin=Finite(buy),sellMargin=Finite(sell)};
    }).ToArray();
    rows.Add(new{symbol=s.Name,minUnits=min,maxUnits=max,stepUnits=step,lotSize=s.LotSize,
      bid=Finite(s.Bid),ask=Finite(s.Ask),tiers=s.DynamicLeverage.Select(t=>new{volume=t.Volume,leverage=t.Leverage}).ToArray(),
      openPositions=Positions.Count(p=>p.SymbolName==name),
      grossUnits=Positions.Where(p=>p.SymbolName==name).Sum(p=>p.VolumeInUnits),
      pendingOrders=PendingOrders.Count(p=>p.SymbolName==name),estimatedMargins=sample});
   }catch(Exception ex){rows.Add(new{symbol=name,error=ex.GetType().Name});}
  }
  var report=new{schema=1,generatedUtc=Server.TimeInUtc,platform="cTrader",isLive=Account.IsLive,accountType=Account.AccountType.ToString(),
    leverage=Account.PreciseLeverage,stopOutLevel=Account.StopOutLevel,
    equity=IncludeMoney?Finite(Account.Equity):null,balance=IncludeMoney?Finite(Account.Balance):null,
    margin=IncludeMoney?Finite(Account.Margin):null,freeMargin=IncludeMoney?Finite(Account.FreeMargin):null,
    openPositions=Positions.Count,pendingOrders=PendingOrders.Count,
    accountPositionLimit="UNKNOWN_REQUIRES_BROKER_CONFIRMATION",
    accountActivityLimit="UNKNOWN_REQUIRES_BROKER_CONFIRMATION",
    aggregateExposureLimit="UNKNOWN_REQUIRES_BROKER_CONFIRMATION",symbols=rows};
  Print("RIZAN_CAPACITY_SNAPSHOT {0}",JsonSerializer.Serialize(report));
  Stop();
 }
 static double? Finite(double x)=>double.IsFinite(x)?x:null;
}
