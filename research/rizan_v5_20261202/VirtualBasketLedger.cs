using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.V5;

public sealed record VirtualChildState(string Id,decimal Requested,decimal Filled,decimal Closed,decimal Realized);
public sealed record FillFragment(string ChildId,string PositionId,decimal Remaining,decimal EntryPrice,decimal RemainingEntryFee);
public sealed record VirtualLedgerSnapshot(decimal Filled,decimal Closed,decimal Remaining,decimal EntryFees,decimal AllocatedEntryFees,
 decimal ExitFees,decimal Swap,decimal Gross,decimal RealizedNet,VirtualChildState[] Children,FillFragment[] Fragments);

// Exact-compatible contract ledger only. Acknowledgement is supplied by the
// caller after authoritative broker reconciliation. No API calls or pricing
// assumptions. FIFO allocation is a research policy, not a promise of same fills.
public sealed class VirtualBasketLedger {
 readonly object gate=new();
 readonly OrderIntent contract;
 readonly decimal valuePerPriceUnit;
 readonly List<VirtualChildState> children;
 readonly List<FillFragment> fragments=new();
 readonly HashSet<string> events=new(StringComparer.Ordinal);
 decimal filled,closed,entryFees,allocatedEntryFees,exitFees,swap,gross,net;
 public VirtualBasketLedger(IEnumerable<OrderIntent> intents,decimal valuePerPriceUnit){
  var rows=intents.ToArray();var grouped=BasketConsolidation.Group(rows);
  if(grouped.Count!=1||valuePerPriceUnit<=0)throw new ArgumentException("INCOMPATIBLE_OR_EMPTY_LEDGER");
  contract=grouped[0].Contract;this.valuePerPriceUnit=valuePerPriceUnit;
  children=rows.Select(x=>new VirtualChildState(x.SignalId,x.Units,0,0,0)).ToList();
 }
 public bool ConfirmFill(string eventId,string positionId,decimal units,decimal price,decimal fee){
  lock(gate){
   if(string.IsNullOrWhiteSpace(eventId)||string.IsNullOrWhiteSpace(positionId)||events.Contains(eventId)||
      units<=0||price<=0||fee<0||units>children.Sum(x=>x.Requested-x.Filled))return false;
   var changes=new List<(int Index,VirtualChildState Child,FillFragment Fragment)>();
   decimal left=units,feeLeft=fee;
   for(int i=0;i<children.Count&&left>0;i++){
    var c=children[i];decimal q=Math.Min(left,c.Requested-c.Filled);if(q<=0)continue;
    decimal part=q==left?feeLeft:Math.Min(feeLeft,fee*q/units);
    changes.Add((i,c with{Filled=c.Filled+q},new(c.Id,positionId,q,price,part)));
    left-=q;feeLeft-=part;
   }
   if(left!=0||feeLeft!=0)throw new InvalidOperationException("FILL_CONSERVATION");
   // Precompute totals before commit, so invalid/overflow operations don't partially apply.
   decimal newFilled=filled+units,newFees=entryFees+fee;
   foreach(var ch in changes){children[ch.Index]=ch.Child;fragments.Add(ch.Fragment);}
   filled=newFilled;entryFees=newFees;events.Add(eventId);return true;
  }
 }
 public bool ConfirmClose(string eventId,string positionId,decimal units,decimal price,decimal fee,decimal signedSwap=0){
  lock(gate){
   if(string.IsNullOrWhiteSpace(eventId)||string.IsNullOrWhiteSpace(positionId)||events.Contains(eventId)||
      units<=0||price<=0||fee<0||units>fragments.Where(x=>x.PositionId==positionId).Sum(x=>x.Remaining))return false;
   var ccopy=children.ToArray();var changes=new List<(int Index,FillFragment Fragment)>();
   decimal left=units,feeLeft=fee,swapLeft=signedSwap,eg=0,ag=0,nn=0;
   decimal sign=contract.Side=="BUY"?1:-1;
   for(int i=0;i<fragments.Count&&left>0;i++){
    var f=fragments[i];if(f.PositionId!=positionId||f.Remaining<=0)continue;
    decimal q=Math.Min(left,f.Remaining);
    decimal ef=q==f.Remaining?f.RemainingEntryFee:Math.Min(f.RemainingEntryFee,f.RemainingEntryFee*q/f.Remaining);
    decimal xf=q==left?feeLeft:Math.Min(feeLeft,fee*q/units);
    decimal sw=q==left?swapLeft:signedSwap*q/units;
    decimal pnl=sign*(price-f.EntryPrice)*q*valuePerPriceUnit,realized=pnl-ef-xf+sw;
    int ci=Array.FindIndex(ccopy,x=>x.Id==f.ChildId);var c=ccopy[ci];
    ccopy[ci]=c with{Closed=c.Closed+q,Realized=c.Realized+realized};
    changes.Add((i,f with{Remaining=f.Remaining-q,RemainingEntryFee=f.RemainingEntryFee-ef}));
    eg+=ef;ag+=pnl;nn+=realized;left-=q;feeLeft-=xf;swapLeft-=sw;
   }
   if(left!=0||feeLeft!=0||swapLeft!=0)throw new InvalidOperationException("CLOSE_CONSERVATION");
   decimal nc=closed+units,ne=allocatedEntryFees+eg,nx=exitFees+fee,ns=swap+signedSwap,ng=gross+ag,nnet=net+nn;
   for(int i=0;i<ccopy.Length;i++)children[i]=ccopy[i];
   foreach(var ch in changes)fragments[ch.Index]=ch.Fragment;
   closed=nc;allocatedEntryFees=ne;exitFees=nx;swap=ns;gross=ng;net=nnet;events.Add(eventId);return true;
  }
 }
 public VirtualLedgerSnapshot Snapshot(){
  lock(gate)return new(filled,closed,filled-closed,entryFees,allocatedEntryFees,exitFees,swap,gross,net,children.ToArray(),fragments.Where(x=>x.Remaining>0).ToArray());
 }
}
