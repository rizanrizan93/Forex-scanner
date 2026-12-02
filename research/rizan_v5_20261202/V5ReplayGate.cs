using System;
using System.Linq;
using System.Globalization;
using System.Collections.Generic;
using cAlgo.API;
using cAlgo.API.Internals;
using Rizan.V5;

// Native simulator pilot ONLY. No live cTrader APIs, asynchronous order transport,
// real leverage tiers, partial fills, consolidation, or scaled child execution.
// Reject instead of resizing an incumbent order whose exact volume is unsafe.
internal sealed class V5ReplayGate {
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_V5_FILL_GATE")=="1";
 public static bool GrowthEnabled=>Enabled&&Environment.GetEnvironmentVariable("RESEARCH_V5_GROWTH_ENVELOPE")=="1";
 readonly OrderAuthority authority;
 readonly Dictionary<string,long> denied=new();
 long revisions,attempts,accepted,resized,preflightCalls,preflightReduced,preflightBlocked;
 readonly GrowthSlotConfig growthConfig;
 readonly double seedCap;
 readonly bool seedSizing;
 public V5ReplayGate(){
  seedSizing=Environment.GetEnvironmentVariable("RESEARCH_V5_SEED_SIZING")=="1";
  seedCap=seedSizing?double.Parse(Environment.GetEnvironmentVariable("RESEARCH_V5_SEED_CAP")??"0.025",CultureInfo.InvariantCulture):.025;
  if(seedCap!=.025&&seedCap!=.04&&seedCap!=.06)throw new ArgumentException("UNREGISTERED_SEED_CAP");
  var profile=Environment.GetEnvironmentVariable("RESEARCH_V5_GROWTH_PROFILE")??"UNCAPPED40";
  growthConfig=profile switch{
   "UNCAPPED40"=>new(SymbolStressCap:.04,UncappedPositions:true),
   "UNCAPPED25"=>new(SymbolStressCap:.025,UncappedPositions:true),
   "BALANCED25"=>new(4,4,2,.025),
   "BALANCED40"=>new(4,4,2,.04),
   "XAU40"=>new(6,2,2,.04),
   "EUR40"=>new(3,5,2,.04),
   _=>throw new ArgumentException("UNREGISTERED_GROWTH_PROFILE")
  };
  var limit=Environment.GetEnvironmentVariable("RESEARCH_V5_BROKER_MAX_POSITIONS");
  if(limit!=null){if(!int.TryParse(limit,NumberStyles.None,CultureInfo.InvariantCulture,out int n)||n<1)throw new ArgumentException("INVALID_EXPLICIT_BROKER_POSITION_LIMIT");growthConfig=growthConfig with{BrokerMaxPositions=n};}
  growthConfig.Validate();
  authority=new(new RiskConfig(SingleBasketLimit:GrowthEnabled?Math.Max(seedCap,growthConfig.SymbolStressCap):seedCap,MaxPositions:growthConfig.PositionLimit));
 }
 static DateTimeOffset Time(DateTime at)=>new(DateTime.SpecifyKind(at,DateTimeKind.Utc));
 public void Observe(DateTime at,double balance,double equity)=>authority.ObserveEquity(Time(at),balance,equity);
 bool Deny(string reason){denied[reason]=denied.GetValueOrDefault(reason)+1;return false;}
 static double PositionRisk(Position p,SymbolsCollection symbols,double feeFactor){
  var s=symbols.GetSymbol(p.SymbolName);
  if(!p.StopLoss.HasValue||!double.IsFinite(p.StopLoss.Value)||p.StopLoss.Value<=0)return double.PositiveInfinity;
  double sign=p.TradeType==TradeType.Buy?1:-1,quote=sign>0?s.Bid:s.Ask;
  double fee=p.SymbolName=="BTCUSD"?s.Ask*.0012:p.SymbolName=="XAUUSD"?.16:.00006;
  return p.VolumeInUnits*(Math.Max(0,sign*(quote-p.StopLoss.Value))+fee*feeFactor);
 }
 BrokerView View(DateTimeOffset at,IAccount a,IReadOnlyList<Position> positions,SymbolsCollection symbols,int pending,double feeFactor){
  double risk=0;bool allProtected=true;
  foreach(var p in positions){
   double pr=PositionRisk(p,symbols,feeFactor);
   if(!double.IsFinite(pr)){allProtected=false;continue;}
   risk+=pr;
  }
  // The stub has no pending-order model. Fail closed if one ever appears.
  return new(++revisions,new AccountSnapshot(at,a.Balance,a.Equity,a.Margin,risk,0,0,positions.Count,pending,pending==0,true,allProtected),
   positions.Select(x=>x.Id.ToString(System.Globalization.CultureInfo.InvariantCulture)).ToArray());
 }
 double SymbolCap(string symbol,DateTime at)=>Environment.GetEnvironmentVariable("RESEARCH_V5_ADAPTIVE_CAPS")=="1"?AdaptiveGrowthBrain.V5Cap(symbol,at,growthConfig.SymbolStressCap):growthConfig.SymbolStressCap;
 double GrowthSize(BrokerView v,IReadOnlyList<Position> positions,SymbolsCollection symbols,string symbol,double desired,double step,double riskUnit,double costUnit,double feeFactor){
  var s=symbols.GetSymbol(symbol);
  return GrowthEnvelope.Size(growthConfig with{SymbolStressCap=SymbolCap(symbol,v.Account.At.UtcDateTime)},v.Account,authority.RiskState,new GrowthCapacityInput(symbol,desired,s.VolumeInUnitsMin,s.VolumeInUnitsMax,step,
   riskUnit,costUnit,s.Ask/s.Leverage,positions.Where(p=>p.SymbolName==symbol).Sum(p=>PositionRisk(p,symbols,feeFactor)),positions.Count(p=>p.SymbolName==symbol)));
 }
 // Sizing before durable intent creation. The existing native engine retains its
 // virtual child accounting and absolute exit contract. The fill gate never
 // silently resizes a growth order after durable intent.
 public double Preflight(DateTime at,IAccount a,IReadOnlyList<Position> positions,SymbolsCollection symbols,int pending,string symbol,double desired,double step,double nativeRiskUnit,double feeFactor){
  if(!GrowthEnabled||desired<=0)return desired;
  preflightCalls++;
  var now=Time(at);authority.ObserveEquity(now,a.Balance,a.Equity);
  var s=symbols.GetSymbol(symbol);
  double spread=Math.Max(0,s.Ask-s.Bid),slip=(symbol=="BTCUSD"?s.Bid*.0001:symbol=="XAUUSD"?.05:.00001)*feeFactor;
  double fee=(symbol=="BTCUSD"?s.Ask*.0005:symbol=="XAUUSD"?.03:.00003)*feeFactor;
  // A conservative pre-send buffer. Actual fill geometry is independently checked.
  double riskUnit=nativeRiskUnit*1.05+spread+2*slip+2*fee,costUnit=spread+slip+fee;
  double q=GrowthSize(View(now,a,positions,symbols,pending,feeFactor),positions,symbols,symbol,desired,step,riskUnit,costUnit,feeFactor);
  if(q<=0)preflightBlocked++;else if(q<desired-1e-8)preflightReduced++;
  return q;
 }
 public bool Admit(string id,DateTime at,IAccount a,IReadOnlyList<Position> positions,SymbolsCollection symbols,int pending,
 TradeType side,string symbol,double volume,double sl,double slip,double feeUnit,double actualVolume,double feeFactor,string label,double absoluteSeedStop,out double admittedVolume){
  admittedVolume=0;
  attempts++;
  if(symbol!="XAUUSD"&&symbol!="EURUSD"&&symbol!="BTCUSD")return Deny("UNKNOWN_SYMBOL");
  if(!double.IsFinite(volume)||volume<=0||!double.IsFinite(sl)||sl<=0||actualVolume!=volume)return Deny("INVALID_VOLUME_OR_PROTECTION");
  var now=Time(at);var s=symbols.GetSymbol(symbol);
  try{
   if(!authority.Observe(View(now,a,positions,symbols,pending,feeFactor),now))return Deny("INVALID_VIEW");
   decimal notional=(decimal)s.Ask,existing=positions.Where(p=>p.SymbolName==symbol).Sum(p=>(decimal)p.VolumeInUnits*notional);
   var spec=new SymbolCapacity((decimal)s.VolumeInUnitsMin,(decimal)s.VolumeInUnitsMax,(decimal)s.VolumeInUnitsStep,notional,existing,existing/(decimal)s.Leverage,new LeverageTier[]{new(null,(decimal)s.Leverage)});
   bool isSeed=label.StartsWith("RZSEED|",StringComparison.Ordinal);
   bool seed=seedSizing&&isSeed,growth=GrowthEnabled&&!isSeed;
   double sign=side==TradeType.Buy?1:-1,quote=side==TradeType.Buy?s.Ask:s.Bid,entry=quote+sign*slip;
   double distance=sl*s.PipSize;
   if(seed||(growth&&symbol!="BTCUSD")){
    if(!double.IsFinite(absoluteSeedStop)||absoluteSeedStop<=0||sign*((sign>0?s.Bid:s.Ask)-absoluteSeedStop)<=0)
     return Deny(seed?"SEED_ANCHOR_CROSSED":"GROWTH_ANCHOR_CROSSED");
    distance=Math.Max(distance,sign*(entry-absoluteSeedStop));
   }
   double costUnit=Math.Max(0,s.Ask-s.Bid)+Math.Abs(slip)+Math.Abs(feeUnit);
   decimal riskUnit=(decimal)(distance+Math.Max(0,s.Ask-s.Bid)+2*Math.Abs(slip)+2*Math.Abs(feeUnit));
   decimal capital=(decimal)Math.Min(a.Balance,a.Equity);
   if(capital<=0)return Deny("NO_CAPITAL");
   double cap=seed?seedCap:growth?SymbolCap(symbol,at):.025;
   if(growth&&GrowthSize(View(now,a,positions,symbols,pending,feeFactor),positions,symbols,symbol,volume,s.VolumeInUnitsStep,(double)riskUnit,costUnit,feeFactor)<volume-1e-8)return Deny("GROWTH_ENVELOPE_CHANGED");
   decimal safeCapital=seed?capital-(decimal)(volume*costUnit):capital;
   if(safeCapital<=0)return Deny("NO_POST_COST_CAPITAL");
   var proposal=new OrderProposal(id,spec,new CapacityRequest((decimal)volume,riskUnit,seed?safeCapital*(decimal)cap/1.5m:capital*.1m,seed?safeCapital*.5m:capital*.5m,1),growth);
   var result=authority.Reserve(proposal,now);
   if(!result.Allowed)return Deny(result.Reason);
   if(result.Plan!.TotalUnits!=(decimal)volume&&!seed){authority.ConfirmRejected(id,false);return Deny("RESIZE_REQUIRED");}
   double requestedVolume=volume;
   volume=(double)result.Plan.TotalUnits;
   if(volume<=0||volume>requestedVolume){authority.ConfirmRejected(id,false);return Deny("INVALID_NORMALIZED_VOLUME");}
   // Include immediate spread/slippage/entry fees in the capital check after fill.
   double cost=volume*(Math.Max(0,s.Ask-s.Bid)+Math.Abs(slip)+Math.Abs(feeUnit));
   double postCapital=Math.Min(a.Balance-volume*Math.Abs(feeUnit),a.Equity-cost);
   var v=View(now,a,positions,symbols,pending,feeFactor);
   if(postCapital<=0||a.Margin+(double)result.Plan.IncrementalMargin>postCapital*.5||
      (v.Account.OpenRisk+(double)result.Plan.Risk)*1.5>postCapital*.10||
      (double)result.Plan.Risk*1.5>postCapital*cap){
    authority.ConfirmRejected(id,false);return Deny("POST_FILL_STRESS");
   }
   if(!authority.MarkSubmitted(id,now)){authority.ConfirmRejected(id,false);return Deny("RESERVATION_STALE");}
   admittedVolume=volume;if(volume<requestedVolume)resized++;
   return true;
  }catch(OverflowException){authority.ConfirmRejected(id,false);return Deny("ARITHMETIC_OVERFLOW");}
 }
 public void Fill(string id,DateTime at,IAccount a,IReadOnlyList<Position> positions,SymbolsCollection symbols,int pending,Position pos,double feeFactor){
  var now=Time(at);var view=View(now,a,positions,symbols,pending,feeFactor);
  if(!authority.Observe(view,now)||!authority.ConfirmVisibleFill(id,pos.Id.ToString(System.Globalization.CultureInfo.InvariantCulture),view.Revision))
   throw new InvalidOperationException("V5_FILL_RECONCILIATION_FAILED");
  accepted++;
 }
 public object Audit()=>new{attempts,accepted,resized,seedSizing,seedCap,growthEnabled=GrowthEnabled,growthConfig,preflightCalls,preflightReduced,preflightBlocked,denied,authority.RiskState,Unresolved=authority.Journal.Count(x=>x.Status=="RESERVED"||x.Status=="SUBMITTED"||x.Status=="UNKNOWN")};
}
