// CP220B: portable coordinator; actual native expert adapters and broker reconciliation are external.
using System;
using System.Linq;
using System.Collections.Generic;
namespace Rizan.Unified;
public sealed record Ticket(Award Award,Reservation Reservation,string State);
public sealed class Coordinator {
 readonly object sync=new();
 readonly Authority authority;
 readonly IExpertAdapter[] adapters;
 readonly Dictionary<string,Ticket> active=new();
 readonly HashSet<string> finished=new();
 Wallet? wallet;
 EvidenceBook book;
 public Coordinator(IEnumerable<IExpertAdapter> source,Authority authority,EvidenceBook book){
  adapters=source.ToArray();this.authority=authority;this.book=book;
  if(adapters.Select(a=>a.Identity).Distinct().Count()!=adapters.Length)throw new ArgumentException("DUPLICATE_ADAPTER");
 }
 // Replacement book is built from verified independent shadow settlements only.
 // Callers must supply provenance validation; this method does not generate evidence.
 public void ReplaceEvidence(EvidenceBook next){lock(sync){book=next;}}
 public void Observe(Wallet next,IReadOnlyCollection<string> acknowledged){
  lock(sync){
   if(acknowledged.Any(id=>!active.TryGetValue(id,out var t)||t.State!="RESERVED")){authority.Fault();throw new InvalidOperationException("INVALID_ACK");}
   authority.Observe(next,acknowledged);
   foreach(var id in acknowledged)active[id]=active[id] with{State="BROKER_RECONCILED"};
   wallet=next;
  }
 }
 // No artificial position limit. Other experts cannot take ownership of an
 // instrument with an active native basket. Same owner may submit add-on intents.
 public Ticket? Decide(){
  lock(sync){
   if(wallet==null||authority.Faulted)return null;
   try{
   var all=new List<Intent>();
   foreach(var a in adapters){
    if(!a.Identity.ParityVerified)continue;
    foreach(var i in a.Collect(wallet.At,wallet)){
     if(i.Contract!=a.Identity||i.At!=wallet.At||finished.Contains(i.Id)||active.ContainsKey(i.Id)){authority.Fault();throw new InvalidOperationException("INVALID_ADAPTER_INTENT");}
     if(active.Values.Any(t=>t.Award.Intent.Contract.Symbol==i.Contract.Symbol&&t.Award.Intent.Contract!=i.Contract))continue;
     all.Add(i);
    }
   }
   var award=new Selector(book,authority).Choose(all,wallet);
   if(award==null)return null;
   var r=authority.TryReserve(award.Intent,award.Units,wallet.Version);
   if(r==null)return null;
   award=award with{Units=r.Units};
   var ticket=new Ticket(award,r,"RESERVED");
   active.Add(r.Id,ticket);
   // Adapter callback must not independently resize or change identity.
   // An exception is ambiguous: retain reservation and fail closed.
   try{adapters.Single(a=>a.Identity==award.Intent.Contract).OnAward(award);}
   catch{authority.Fault();throw;}
   return ticket;
   }catch{authority.Fault();throw;}
  }
 }
 public void Reject(string id){
  lock(sync){
   if(!active.TryGetValue(id,out var t)||t.State!="RESERVED"){authority.Fault();throw new InvalidOperationException("INVALID_REJECT");}
   authority.Reject(id);active.Remove(id);finished.Add(id);
  }
 }
 public void Settle(string id,DateTime known,double pnl){
  lock(sync){
   if(!active.TryGetValue(id,out var t)||t.State!="BROKER_RECONCILED"||known.Kind!=DateTimeKind.Utc||known<t.Award.Intent.At||wallet==null||known>wallet.At||!double.IsFinite(pnl)){authority.Fault();throw new InvalidOperationException("INVALID_SETTLEMENT");}
   // A settlement updates expert lifecycle; paired independent evidence is
   // separate and must never be inferred from one executed portfolio path.
   try{adapters.Single(a=>a.Identity==t.Award.Intent.Contract).OnSettlement(id,known,pnl);}
   catch{authority.Fault();throw;}
   active.Remove(id);finished.Add(id);
  }
 }
 public void Ambiguous(){authority.Fault();}
 public Ticket[] Active(){lock(sync)return active.Values.ToArray();}
}
