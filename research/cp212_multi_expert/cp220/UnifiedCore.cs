// CP220A research-only portable core. No broker API, calendar routing or order authority.
using System;
using System.Linq;
using System.Collections.Generic;
namespace Rizan.Unified;

public sealed record Contract(string Expert,string Configuration,string Symbol,int Side,bool ParityVerified);
public sealed record Outcome(Contract Contract,DateTime Signal,DateTime Known,double WalletNormal,double WalletStress,double ReturnNormal,double ReturnStress,string Provenance,bool Independent);
public sealed record Intent(string Id,Contract Contract,DateTime At,double DesiredUnits,double MinUnits,double Step,double MarginPerUnit,double EntryCostPerUnit,double StressLossPerUnit,bool Incumbent);
public sealed record Wallet(long Version,DateTime At,double Balance,double Equity,double Peak,double UsedMargin,double StressOpenLoss,bool Reconciled);
public sealed record Score(string State,int Count,double Lower);
public sealed record Award(Intent Intent,double Units,Score Score);
public sealed record Reservation(string Id,Contract Contract,double Units,double Margin,double Cost,double Loss,long Version);
public interface IExpertAdapter {
 Contract Identity {get;}
 // Native implementations retain private lifecycle, geometry and pending orders.
 IReadOnlyList<Intent> Collect(DateTime at,Wallet wallet);
 void OnAward(Award award);
 void OnSettlement(string basketId,DateTime known,double netPnl);
}
public sealed class EvidenceBook {
 readonly Outcome[] rows;
 public EvidenceBook(IEnumerable<Outcome> source) {
  rows=source.ToArray();
  if(rows.Any(r=>r.Contract==null||string.IsNullOrWhiteSpace(r.Provenance)||r.Signal.Kind!=DateTimeKind.Utc||r.Known.Kind!=DateTimeKind.Utc||r.Known<=r.Signal||!Positive(r.WalletNormal)||!Positive(r.WalletStress)||!double.IsFinite(r.ReturnNormal)||!double.IsFinite(r.ReturnStress)||r.ReturnNormal<=-1||r.ReturnStress<=-1)) throw new ArgumentException("INVALID_EVIDENCE");
  if(rows.GroupBy(r=>(r.Contract,r.Signal)).Any(g=>g.Count()!=1))throw new ArgumentException("DUPLICATE_EVIDENCE");
 }
 static bool Positive(double x)=>double.IsFinite(x)&&x>0;
 public Score Evaluate(Intent i,double wallet){
  if(!i.Contract.ParityVerified||!Positive(wallet))return new("UNVERIFIED",0,0);
  var a=rows.Where(r=>r.Independent&&r.Contract==i.Contract&&r.Known<i.At&&r.Known>=i.At.AddDays(-730)&&r.WalletNormal>=wallet*.5&&r.WalletNormal<=wallet*2&&r.WalletStress>=wallet*.5&&r.WalletStress<=wallet*2).OrderBy(r=>r.Known).ThenBy(r=>r.Signal).TakeLast(32).ToArray();
  if(a.Length<8)return new("UNKNOWN",a.Length,0);
  (double Lo,double Hi) B(Func<Outcome,double> f){var v=a.Select(r=>Math.Log(1+f(r))).ToArray();double m=v.Average(),se=Math.Sqrt(v.Sum(x=>(x-m)*(x-m))/(v.Length-1)/v.Length);return(m-se,m+se);}
  var n=B(r=>r.ReturnNormal);var s=B(r=>r.ReturnStress);double lower=Math.Min(n.Lo,s.Lo);
  return new(lower>0?"QUALIFIED":Math.Max(n.Hi,s.Hi)<0?"NEGATIVE":"UNCERTAIN",a.Length,lower);
 }
}
// One wallet, conservative aggregate stress loss (no assumed hedging credit).
// A reservation stays active until explicit broker reconciliation. No arbitrary position cap.
public sealed class Authority {
 readonly object sync=new();
 readonly Dictionary<string,Reservation> pending=new();
 readonly HashSet<string> used=new();
 Wallet? w;
 bool fault;
 static bool Fin(double x)=>double.IsFinite(x)&&x>=0;
 public void Observe(Wallet next,IReadOnlyCollection<string> reconciledIds){
  lock(sync){
   if(next.At.Kind!=DateTimeKind.Utc||!next.Reconciled||next.Version<0||!Fin(next.Balance)||!Fin(next.Equity)||!Fin(next.Peak)||next.Peak<next.Equity||!Fin(next.UsedMargin)||!Fin(next.StressOpenLoss)||next.Peak<=0||next.Equity<=0||(w!=null&&(next.Version<=w.Version||next.At<w.At||next.Peak<w.Peak))){fault=true;throw new InvalidOperationException("INVALID_WALLET_SNAPSHOT");}
   if(reconciledIds.Distinct().Count()!=reconciledIds.Count||reconciledIds.Any(id=>!pending.ContainsKey(id))){fault=true;throw new InvalidOperationException("UNKNOWN_RECONCILIATION");}
   foreach(var id in reconciledIds)pending.Remove(id);
   w=next;
  }
 }
 public void Fault(){lock(sync)fault=true;}
 public bool Faulted{get{lock(sync)return fault;}}
 public int PendingCount{get{lock(sync)return pending.Count;}}
 double Fit(Intent i){
  if(fault||w==null||!i.Contract.ParityVerified||i.At!=w.At||string.IsNullOrWhiteSpace(i.Id)||used.Contains(i.Id)||!Fin(i.DesiredUnits)||!Fin(i.MinUnits)||!Fin(i.Step)||i.Step<=0||i.MinUnits<=0||i.DesiredUnits<i.MinUnits||!Fin(i.MarginPerUnit)||i.MarginPerUnit<=0||!Fin(i.EntryCostPerUnit)||!Fin(i.StressLossPerUnit)||i.StressLossPerUnit<=0||i.Contract.Side!=1&&i.Contract.Side!=-1||w.Equity<=.4*w.Peak)return 0;
  double cost=pending.Values.Sum(r=>r.Cost),margin=w.UsedMargin+pending.Values.Sum(r=>r.Margin),loss=w.StressOpenLoss+pending.Values.Sum(r=>r.Loss);
  // Cost-adjusted remaining equity and DD floor; conservative min(balance,equity).
  double reference=Math.Min(w.Balance,w.Equity)-cost;
  double m=(.5*reference-margin)/(i.MarginPerUnit+.5*i.EntryCostPerUnit);
  double d=(w.Equity-cost-loss-.4*w.Peak)/(i.StressLossPerUnit+i.EntryCostPerUnit);
  double u=Math.Min(i.DesiredUnits,Math.Min(m,d));
  if(!double.IsFinite(u)||u<i.MinUnits)return 0;
  u=Math.Floor(u/i.Step)*i.Step;
  // Strict drawdown floor, never round up through the budget.
  if(w.Equity-cost-loss-u*(i.StressLossPerUnit+i.EntryCostPerUnit)<=.4*w.Peak)u-=i.Step;
  if(u<i.MinUnits||margin+u*i.MarginPerUnit>.5*(reference-u*i.EntryCostPerUnit)||w.Equity-cost-loss-u*(i.StressLossPerUnit+i.EntryCostPerUnit)<=.4*w.Peak)return 0;
  return u;
 }
 public double Capacity(Intent i){lock(sync)return Fit(i);}
 public Reservation? TryReserve(Intent i,double maxUnits,long expectedVersion){
  lock(sync){
   if(w==null||w.Version!=expectedVersion||!Fin(maxUnits)||maxUnits<=0)return null;
   var limited=i with{DesiredUnits=Math.Min(i.DesiredUnits,maxUnits)};
   double u=Fit(limited);if(u<=0)return null;
   var r=new Reservation(i.Id,i.Contract,u,u*i.MarginPerUnit,u*i.EntryCostPerUnit,u*i.StressLossPerUnit,w.Version);
   pending.Add(r.Id,r);used.Add(r.Id);return r;
  }
 }
 // Definitive rejected/cancelled request only; ambiguous acknowledgement must Fault().
 public void Reject(string id){lock(sync){if(!pending.Remove(id)){fault=true;throw new InvalidOperationException("UNKNOWN_REJECTION");}}}
}
public sealed class Selector {
 readonly EvidenceBook book;readonly Authority authority;
 public Selector(EvidenceBook book,Authority authority){this.book=book;this.authority=authority;}
 public Award? Choose(IEnumerable<Intent> candidates,Wallet wallet){
  var a=candidates.ToArray();
  if(a.Any(i=>i.At!=wallet.At)||a.Select(i=>i.Id).Distinct().Count()!=a.Length||a.Count(i=>i.Incumbent)>1)throw new ArgumentException("DECISION_BATCH_INVALID");
  var viable=a.Select(i=>new Award(i,authority.Capacity(i),book.Evaluate(i,Math.Min(wallet.Balance,wallet.Equity)))).Where(x=>x.Units>=x.Intent.MinUnits&&x.Units>0).ToArray();
  return viable.Where(x=>x.Score.State=="QUALIFIED").OrderByDescending(x=>x.Score.Lower).ThenByDescending(x=>x.Intent.Incumbent).ThenBy(x=>x.Intent.Id,StringComparer.Ordinal).FirstOrDefault()
      ??viable.FirstOrDefault(x=>x.Intent.Incumbent&&(x.Score.State=="UNKNOWN"||x.Score.State=="UNCERTAIN"));
 }
}
