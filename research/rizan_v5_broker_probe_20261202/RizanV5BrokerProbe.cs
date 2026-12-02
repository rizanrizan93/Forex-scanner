using System;
using System.Linq;
using System.Text.Json;
using cAlgo.API;

namespace Rizan.Research {
 [Robot(TimeZone=TimeZones.UTC,AccessRights=AccessRights.None)]
 public class RizanV5BrokerProbe:Robot {
  [Parameter("Symbol list",DefaultValue="XAUUSD,EURUSD,BTCUSD")]
  public string SymbolList{get;set;}="XAUUSD,EURUSD,BTCUSD";
  static double? N(double x)=>double.IsFinite(x)?x:null;
  void Emit(object obj)=>Print("RIZAN_V5_BROKER_PROBE {0}",JsonSerializer.Serialize(obj));
  protected override void OnStart(){
   // Intentionally DEMO only. No order methods, network, persistence, or credentials.
   if(Account.IsLive){Print("RIZAN_V5_BROKER_PROBE LIVE_ACCOUNT_REFUSED");Stop();return;}
   try {
    Emit(new{schema="RIZAN_BROKER_PROBE_V1",at=Server.TimeInUtc,broker=Account.BrokerName,
     demo=true,currency=Account.Asset.Name,accountType=Account.AccountType.ToString(),
     leverage=N(Account.PreciseLeverage),stopoutPct=N(Account.StopOutLevel),
     openPositions=Positions.Count,pendingOrders=PendingOrders.Count});
    foreach(var name in SymbolList.Split(',').Select(x=>x.Trim()).Where(x=>x.Length>0).Distinct(StringComparer.Ordinal)){
     try{
      var s=Symbols.GetSymbol(name);
      if(s==null){Emit(new{symbol=name,error="SYMBOL_NOT_FOUND"});continue;}
      var sizes=new[]{s.VolumeInUnitsMin,s.VolumeInUnitsMin*10,s.VolumeInUnitsMin*100,s.VolumeInUnitsMax/10,s.VolumeInUnitsMax}
       .Select(x=>s.NormalizeVolumeInUnits(Math.Min(s.VolumeInUnitsMax,x),RoundingMode.Down))
       .Where(x=>double.IsFinite(x)&&x>=s.VolumeInUnitsMin&&x<=s.VolumeInUnitsMax).Distinct().OrderBy(x=>x).ToArray();
      var tiers=s.DynamicLeverage.Select(x=>new{upperNotionalUsd=N(x.Volume),leverage=N(x.Leverage)}).ToArray();
      var margin=sizes.Select(u=>new{units=u,buy=N(s.GetEstimatedMargin(TradeType.Buy,u)),sell=N(s.GetEstimatedMargin(TradeType.Sell,u))}).ToArray();
      Emit(new{symbol=s.Name,baseAsset=s.BaseAsset.Name,quoteAsset=s.QuoteAsset.Name,
       bid=N(s.Bid),ask=N(s.Ask),lotSize=s.LotSize,min=N(s.VolumeInUnitsMin),max=N(s.VolumeInUnitsMax),step=N(s.VolumeInUnitsStep),
       pipSize=N(s.PipSize),pipValue=N(s.PipValue),tickSize=N(s.TickSize),tickValue=N(s.TickValue),
       commission=N(s.Commission),commissionType=s.CommissionType.ToString(),minCommission=N(s.MinCommission),minCommissionType=s.MinCommissionType.ToString(),
       swapLong=N(s.SwapLong),swapShort=N(s.SwapShort),tiers,estimatedMargin=margin,
       disclaimer="DEMO snapshot; not a live contract, historical margin model or fill certification"});
     }catch(Exception e){Emit(new{symbol=name,error=e.GetType().Name});}
    }
    Print("RIZAN_V5_BROKER_PROBE COMPLETE_READ_ONLY");
   }catch(Exception e){Print("RIZAN_V5_BROKER_PROBE FAILED {0}",e.GetType().Name);}
   finally{Stop();}
  }
 }
}
