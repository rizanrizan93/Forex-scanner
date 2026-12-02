using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.V5;

// Single process authority, not a distributed lock or durable broker journal.
// BrokerView must be sourced from a reconciled authoritative account, with
// external pending exposure included in AccountSnapshot.Reserved*.
public sealed record BrokerView(long Revision,AccountSnapshot Account,IReadOnlyCollection<string> PositionIds);
public sealed record OrderProposal(string Id,SymbolCapacity Symbol,CapacityRequest Request,bool BudgetEnvelope=false);
public sealed record AdmissionResult(bool Allowed,string Reason,CapacityPlan? Plan);
public sealed record Reservation(string Id,long AtRevision,decimal Units,double Risk,double Margin,int Slots,string Status);
public sealed class OrderAuthority {
 readonly object gate=new();
 readonly RiskConfig config;
 readonly PortfolioRiskGovernor governor;
 readonly Dictionary<string,Reservation> orders=new(StringComparer.Ordinal);
 readonly HashSet<string> confirmedPositionIds=new(StringComparer.Ordinal);
 HashSet<string> preSubmitPositions=new(StringComparer.Ordinal);
 long revision=-1;
 BrokerView? view;
 public OrderAuthority(RiskConfig cfg){config=cfg;governor=new(cfg);}
 public RiskState RiskState {get{lock(gate)return governor.State;}}
 public Reservation[] Journal {get{lock(gate)return orders.Values.ToArray();}}
 // A single unresolved order is intentional for V5 pilot. Retain reservations
 // until definite rejection or account reconciliation proves visible fill.
 bool Unresolved=>orders.Values.Any(x=>x.Status=="RESERVED"||x.Status=="SUBMITTED"||x.Status=="UNKNOWN");
 static AdmissionResult Deny(string why)=>new(false,why,null);
 public bool Observe(BrokerView v,DateTimeOffset now){
  lock(gate){
   if(v==null||v.Account==null||v.PositionIds==null||v.Revision<=revision||
      v.Account.At>now||now-v.Account.At>TimeSpan.FromSeconds(config.MaxSnapshotAgeSeconds)||
      (view!=null&&v.Account.At<view.Account.At)||
      v.PositionIds.Count!=v.Account.Positions||v.PositionIds.Any(string.IsNullOrWhiteSpace)||
      v.PositionIds.Distinct(StringComparer.Ordinal).Count()!=v.PositionIds.Count)return false;
   // The invalid request cannot place an order, but advances the drawdown latch.
   var d=governor.Evaluate(v.Account,new RiskRequest(0,0,0),now);
   if(d.Reason=="INVALID_ACCOUNT"||d.Reason=="STALE_OR_NONMONOTONIC")return false;
   revision=v.Revision;view=new(v.Revision,v.Account,v.PositionIds.ToArray());return true;
  }
 }
 // Update high-water mark without inventing a new broker position revision.
 // Caller supplies real observed equity, never a future/forecast mark.
 public void ObserveEquity(DateTimeOffset at,double balance,double equity){
  lock(gate){governor.Evaluate(new AccountSnapshot(at,balance,equity,0,0,0,0,0,0,false,false,false),new RiskRequest(0,0,0),at);}
 }
 public AdmissionResult Reserve(OrderProposal p,DateTimeOffset now){
  lock(gate){
   if(p==null||string.IsNullOrWhiteSpace(p.Id))return Deny("INVALID_ID");
   if(orders.ContainsKey(p.Id))return Deny("DUPLICATE_ID");
   if(view==null)return Deny("NO_RECONCILED_VIEW");
   if(Unresolved)return Deny("UNRESOLVED_SUBMISSION");
   var a=view.Account;
   if(now<a.At||now-a.At>TimeSpan.FromSeconds(config.MaxSnapshotAgeSeconds))return Deny("STALE_VIEW");
   // Pilot: exactly one child order; preserve incumbent child-volume semantics.
   var v=p.Request with{FreePositionSlots=Math.Min(1,p.Request.FreePositionSlots)};
   CapacityPlan first=BrokerCapacityPlanner.Plan(p.Symbol,v);
   if(!first.Allowed)return Deny(first.Reason);
   var q=governor.Evaluate(a,new RiskRequest((double)first.Risk,(double)first.IncrementalMargin,first.OrderUnits.Count,p.BudgetEnvelope),now);
   if(!q.Allowed)return Deny(q.Reason);
   // A scale applies once. Re-run the nonlinear margin and volume planner
   // at the reduced budget, then independently check exact hard budgets.
   try{
    var sized=v with{DesiredUnits=first.TotalUnits*(decimal)q.Scale,
     RiskBudget=Math.Min(v.RiskBudget,first.Risk*(decimal)q.Scale),
     MarginBudget=Math.Min(v.MarginBudget,first.IncrementalMargin*(decimal)q.Scale)};
    var plan=BrokerCapacityPlanner.Plan(p.Symbol,sized);
    if(!plan.Allowed)return Deny(plan.Reason);
    decimal capital=(decimal)Math.Min(a.Balance,a.Equity);
    decimal risk=((decimal)a.OpenRisk+(decimal)a.ReservedRisk+plan.Risk)*(decimal)config.StressFactor;
    decimal margin=(decimal)a.Margin+(decimal)a.ReservedMargin+plan.IncrementalMargin;
    if(plan.OrderUnits.Count!=1||plan.TotalUnits>sized.DesiredUnits||
       risk>capital*(decimal)config.OpenRiskLimit||
       plan.Risk*(decimal)config.StressFactor>capital*(decimal)config.SingleBasketLimit||
       margin>capital*(decimal)config.MarginLimit||
       (decimal)a.Equity-margin<(decimal)a.Equity*(decimal)config.MinimumFreeMarginFraction||
       (config.MaxPositions.HasValue&&(long)a.Positions+a.ReservedPositions+plan.OrderUnits.Count>config.MaxPositions.Value))
       return Deny("POST_NORMALIZATION_RISK");
    orders.Add(p.Id,new Reservation(p.Id,revision,plan.TotalUnits,(double)plan.Risk,(double)plan.IncrementalMargin,1,"RESERVED"));
    return new(true,"RESERVED",plan);
   }catch(OverflowException){return Deny("ARITHMETIC_OVERFLOW");}
  }
 }
 public bool MarkSubmitted(string id,DateTimeOffset now){
  lock(gate){
   if(!orders.TryGetValue(id,out var r)||r.Status!="RESERVED"||view==null||
      view.Revision!=r.AtRevision||now<view.Account.At||
      now-view.Account.At>TimeSpan.FromSeconds(config.MaxSnapshotAgeSeconds))return false;
   preSubmitPositions=new HashSet<string>(view.PositionIds,StringComparer.Ordinal);
   orders[id]=r with{Status="SUBMITTED"};return true;
  }
 }
 // Only use for definitive broker rejection or cancellation BEFORE submit.
 public bool ConfirmRejected(string id,bool brokerDefinitive){
  lock(gate){
   if(!orders.TryGetValue(id,out var r))return false;
   if(r.Status=="RESERVED"||(brokerDefinitive&&(r.Status=="SUBMITTED"||r.Status=="UNKNOWN"))){
    orders[id]=r with{Status="REJECTED"};return true;
   }return false;
  }
 }
 public bool MarkUnknown(string id){
  lock(gate){
   if(!orders.TryGetValue(id,out var r)||r.Status!="SUBMITTED")return false;
   orders[id]=r with{Status="UNKNOWN"};return true;
  }
 }
 // Caller supplies broker-confirmed client-id -> position-id mapping; this
 // method does not authenticate the broker. Snapshot must include that fill.
 public bool ConfirmVisibleFill(string id,string positionId,long observedRevision){
  lock(gate){
   if(!orders.TryGetValue(id,out var r)||(r.Status!="SUBMITTED"&&r.Status!="UNKNOWN")||
      view==null||view.Revision!=observedRevision||observedRevision<=r.AtRevision||
      !view.Account.Reconciled||!view.Account.FeedHealthy||
      string.IsNullOrWhiteSpace(positionId)||preSubmitPositions.Contains(positionId)||confirmedPositionIds.Contains(positionId)||
      !view.PositionIds.Contains(positionId,StringComparer.Ordinal))return false;
   confirmedPositionIds.Add(positionId);orders[id]=r with{Status="FILLED_VISIBLE"};return true;
  }
 }
}
