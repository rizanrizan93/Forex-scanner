using System;
using System.Linq;
using System.Collections.Generic;
using cAlgo.API;
using Rizan.Portfolio;
using Rizan.Unified;
// Research-only synchronous replay broker adapter. Native order geometry is immutable.
// The coordinator owns each native child order from reservation through confirmed close.
static class Cp220Execution {
 sealed class NativeAdapter:IExpertAdapter {
  public Contract Identity{get;}
  public Intent? Next;
  public NativeAdapter(Contract c){Identity=c;}
  public IReadOnlyList<Intent> Collect(DateTime at,Wallet wallet)=>Next==null?Array.Empty<Intent>():new[]{Next};
  public void OnAward(Award a){if(Next==null||a.Intent!=Next||a.Units!=Next.DesiredUnits)throw new Exception("CP220D_NATIVE_INTENT_CHANGED");Next=null;}
  public void OnSettlement(string id,DateTime known,double netPnl){}
 }
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220D_EXECUTION")=="1";
 static Authority authority=new();
 static Coordinator coordinator=new(Array.Empty<IExpertAdapter>(),authority,new EvidenceBook(Array.Empty<Outcome>()));
 static readonly Dictionary<Contract,NativeAdapter> adapters=new();
 static readonly Dictionary<long,(string Id,string Symbol,string Label,double Units,TradeType Side)> owned=new();
 static double peak=100,pnl;
 static long version,requests,reserved,filled,settled,rejected,blocked,ambiguous,maxActive,maxPending;
 static int cursor;
 static string? awaiting;
 public static void Reset(){
  authority=new();coordinator=new(Array.Empty<IExpertAdapter>(),authority,new EvidenceBook(Array.Empty<Outcome>()));adapters.Clear();owned.Clear();
  peak=100;pnl=0;version=requests=reserved=filled=settled=rejected=blocked=ambiguous=maxActive=maxPending=0;cursor=0;awaiting=null;
 }
 static DateTime Utc(DateTime at)=>DateTime.SpecifyKind(at,DateTimeKind.Utc);
 static Wallet Snapshot(RizanPortfolio h){
  peak=Math.Max(peak,h.Account.Equity);
  return new(++version,Utc(h.Server.TimeInUtc),h.Account.Balance,h.Account.Equity,peak,h.Account.Margin,2*h.GuardOpenRisk(),true);
 }
 static void Fault(string why){ambiguous++;coordinator.Ambiguous();throw new InvalidOperationException("CP220D_"+why);}
 // No recursive snapshot while a simulated broker request is in flight.
 public static void Observe(RizanPortfolio h){
  if(!Enabled)return;
  peak=Math.Max(peak,h.Account.Equity);
  if(awaiting!=null)return;
  if(h.History.Count<cursor)Fault("HISTORY_SHRANK");
  if(h.History.Count==cursor)return;
  coordinator.Observe(Snapshot(h),Array.Empty<string>());
  while(cursor<h.History.Count){
   var z=h.History[cursor++];
   if(!owned.TryGetValue(z.PositionId,out var a)||a.Symbol!=z.SymbolName||a.Label!=z.Label||a.Units!=z.VolumeInUnits||a.Side!=z.TradeType||h.Positions.Any(p=>p.Id==z.PositionId))Fault("SETTLEMENT_IDENTITY");
   coordinator.Settle(a.Id,Utc(z.ClosingTime),z.NetProfit);
   owned.Remove(z.PositionId);settled++;pnl+=z.NetProfit;
  }
 }
 static Contract Identity(string symbol,TradeType side,string label){
  string expert=label.StartsWith("RZSEED|",StringComparison.Ordinal)?"CP136A_SEED":label.StartsWith("RZADDON|",StringComparison.Ordinal)?"NATIVE_ADDON":symbol=="XAUUSD"?"NATIVE_XAU":symbol=="EURUSD"?"NATIVE_EUR":"NATIVE_BTC";
  // Actual family and basket ownership remain in native state. This is order-owner identity.
  return new(expert,"CP220C-native-order",symbol,side==TradeType.Buy?1:-1,true);
 }
 public static void Before(RizanPortfolio h,TradeType side,string symbol,double units,string label,double sl){
  if(!Enabled)return;
  requests++;
  if(awaiting!=null||authority.Faulted)Fault("REQUEST_WHILE_PENDING");
  Observe(h);
  if(h.Positions.Any(p=>!owned.ContainsKey(p.Id)))Fault("UNTRACKED_POSITION");
  var s=h.Symbols.GetSymbol(symbol);
  double value=s.PipValue/s.PipSize,spread=s.Ask-s.Bid,feeFactor=h.FeeFactor;
  double friction=(spread+(symbol=="XAUUSD"?.16:symbol=="EURUSD"?.00008:s.Bid*.0012)*feeFactor)*value;
  double loss=2*(sl*s.PipSize*value+friction);
  var wallet=Snapshot(h);coordinator.Observe(wallet,Array.Empty<string>());
  var c=Identity(symbol,side,label);
  if(!adapters.TryGetValue(c,out var a)){a=new(c);adapters.Add(c,a);coordinator.Register(a);}
  var i=new Intent(label,c,wallet.At,units,units,s.VolumeInUnitsStep,s.GetEstimatedMargin(side,units)/units,friction,loss,true);
  if(units<=0||sl<=0||authority.Capacity(i)+1e-8<units){blocked++;throw new InvalidOperationException("CP220D_NATIVE_VOLUME_OUTSIDE_RESERVATION "+label);}
  a.Next=i;
  var t=coordinator.Decide();
  if(t==null||t.Reservation.Id!=label||t.Reservation.Units!=units)Fault("RESERVATION_MISMATCH");
  awaiting=label;reserved++;
  maxPending=Math.Max(maxPending,authority.PendingCount);maxActive=Math.Max(maxActive,coordinator.Active().Length);
 }
 public static void After(RizanPortfolio h,TradeType side,string symbol,double units,string label,TradeResult r){
  if(!Enabled)return;
  if(awaiting!=label)Fault("ACK_WITHOUT_RESERVATION");
  if(!r.IsSuccessful||r.Position==null){
   // Only this synchronous replay stub can prove a definitive no-fill.
   if(r.Position!=null||h.Positions.Any(p=>p.Label==label)||h.History.Any(p=>p.Label==label))Fault("AMBIGUOUS_REJECT");
   coordinator.Reject(label);rejected++;awaiting=null;return;
  }
  var p=r.Position;
  if(p.Label!=label||p.SymbolName!=symbol||p.TradeType!=side||p.VolumeInUnits!=units||!h.Positions.Any(z=>z.Id==p.Id)||owned.ContainsKey(p.Id))Fault("FILL_IDENTITY");
  owned.Add(p.Id,(label,symbol,label,units,side));
  coordinator.Observe(Snapshot(h),new[]{label});filled++;awaiting=null;
  Observe(h);
 }
 public static void Uncertain(){if(Enabled&&awaiting!=null){ambiguous++;coordinator.Ambiguous();}}
 public static object Report(RizanPortfolio h){
  if(Enabled){
   Observe(h);
   if(awaiting!=null||owned.Count!=0||authority.PendingCount!=0||coordinator.Active().Length!=0||filled!=settled||reserved!=filled+rejected||requests!=reserved||authority.Faulted)Fault("TERMINAL_UNRECONCILED");
  }
  return new{Enabled,Requests=requests,Reserved=reserved,Filled=filled,Settled=settled,Rejected=rejected,Blocked=blocked,Ambiguous=ambiguous,MaxActive=maxActive,MaxPending=maxPending,Pending=authority.PendingCount,OpenOwned=owned.Count,SettledPnl=pnl,Faulted=authority.Faulted,Policy="actual synchronous simulated native order reservation and fill/close reconciliation; no volume modification; fail on capacity breach; native basket queue and protection retained"};
 }
}
