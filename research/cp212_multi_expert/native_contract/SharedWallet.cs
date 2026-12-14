// Research-only shared-wallet contract. No cTrader or order-sending dependencies.
namespace Rizan.MultiExpert;
public sealed record Observation(string Id,string Donor,string Profile,long Enter,long CloseNormal,long CloseStress,long Received,string Symbol,int Side,string Regime,double Normal,double Stress);
public sealed record Edge(string Status,int Count,double Lower);
public sealed class Expert {
 public string Id {get;} public string Profile {get;} public bool Verified {get;} public bool Incumbent {get;}
 readonly Dictionary<string,Observation> history=new(StringComparer.Ordinal);
 public Expert(string id,string profile,bool verified,bool incumbent=false) {
  if(string.IsNullOrWhiteSpace(id)||string.IsNullOrWhiteSpace(profile))throw new ArgumentException("identity");
  Id=id; Profile=profile; Verified=verified; Incumbent=incumbent;
 }
 public void Learn(Observation x) {
  if(x.Donor!=Id||x.Profile!=Profile||string.IsNullOrWhiteSpace(x.Id)||x.Enter<0||x.CloseNormal<x.Enter||x.CloseStress<x.Enter||x.Received<Math.Max(x.CloseNormal,x.CloseStress)||!ValidScope(x.Symbol,x.Side)||string.IsNullOrWhiteSpace(x.Regime)||!double.IsFinite(x.Normal)||!double.IsFinite(x.Stress)||x.Normal<=-1||x.Stress<=-1)throw new ArgumentException("observation");
  if(!history.TryAdd(x.Id,x))throw new InvalidOperationException("duplicate observation");
 }
 internal static bool ValidScope(string symbol,int side)=>(symbol is "XAUUSD" or "EURUSD" or "BTCUSD")&&(side is 1 or -1);
 public Edge Score(long at,string symbol,int side,string regime) {
  const long window=730L*86400000;
  var parent=history.Values.Where(x=>x.Received<at&&x.Received>=at-window&&x.Symbol==symbol&&x.Side==side).OrderBy(x=>x.Received).ThenBy(x=>x.Id,StringComparer.Ordinal).TakeLast(64).ToArray();
  var local=parent.Where(x=>x.Regime==regime).ToArray();var a=local.Length>=8?local:parent;
  if(a.Length<(local.Length>=8?8:16))return new("unknown",a.Length,double.NegativeInfinity);
  (double lo,double hi) Bound(IEnumerable<double> vals) {
   var v=vals.Select(x=>Math.Log(1+x)).ToArray();double m=v.Average(),se=Math.Sqrt(v.Sum(x=>(x-m)*(x-m))/(v.Length-1)/v.Length);return(m-se,m+se);
  }
  var n=Bound(a.Select(x=>x.Normal));var s=Bound(a.Select(x=>x.Stress));
  return new(n.lo>0&&s.lo>0?"positive":n.hi<0&&s.hi<0?"negative":"uncertain",a.Length,Math.Min(n.lo,s.lo));
 }
}
public sealed record Intent(string Id,string Donor,string Profile,string Opportunity,long At,string Symbol,int Side,string Regime,double Margin,double StressLoss,bool NativeAffordable);
public sealed record Exposure(string Id,string Donor,string Symbol,int Side,string Opportunity);
public sealed record Snapshot(long At,double Equity,double UsedMargin,double OpenStressLoss,double StressBudget,IReadOnlyList<Exposure> Open);
public sealed record Reservation(Intent Intent,Edge Edge);
public sealed record Decision(IReadOnlyList<Reservation> Accepted,IReadOnlyDictionary<string,string> Rejected);
public sealed record Settlement(string IntentId,string Status);
public sealed class SharedWallet {
 readonly Dictionary<string,Expert> experts;
 readonly Dictionary<string,Reservation> pending=new(StringComparer.Ordinal);
 readonly Dictionary<string,Intent> filled=new(StringComparer.Ordinal);
 readonly HashSet<string> seen=new(StringComparer.Ordinal);
 readonly object gate=new(); long last=-1,reconciled=-1;
 public SharedWallet(IEnumerable<Expert> e) {
  experts=e.ToDictionary(x=>x.Id,StringComparer.Ordinal);
  if(experts.Values.Count(x=>x.Incumbent&&x.Verified)!=1||experts.Values.Count(x=>x.Incumbent)!=1)throw new ArgumentException("exactly one verified incumbent");
 }
 static bool Money(double x)=>double.IsFinite(x)&&x>=0;
 static string Key(string symbol,int side,string opportunity)=>symbol+"|"+side+"|"+opportunity;
 public Decision Plan(Snapshot s,IReadOnlyList<Intent> intents) {lock(gate) {
  if(s.At<0||s.At<=last||s.At<reconciled||pending.Count!=0||!Money(s.Equity)||s.Equity==0||!Money(s.UsedMargin)||!Money(s.OpenStressLoss)||!Money(s.StressBudget)||s.StressBudget>s.Equity||s.Open.Select(x=>x.Id).Distinct(StringComparer.Ordinal).Count()!=s.Open.Count||intents.Select(x=>x.Id).Distinct(StringComparer.Ordinal).Count()!=intents.Count)throw new InvalidOperationException("invalid or stale snapshot");
  // A filled intent remains owned until a separately verified terminal close.
  foreach(var v in filled.Values)if(!s.Open.Any(x=>x.Id==v.Id&&x.Donor==v.Donor&&x.Symbol==v.Symbol&&x.Side==v.Side&&x.Opportunity==v.Opportunity))throw new InvalidOperationException("unreconciled open ownership");
  foreach(var x in s.Open)if(!filled.ContainsKey(x.Id))throw new InvalidOperationException("foreign or unregistered exposure");
  var rejected=new Dictionary<string,string>(StringComparer.Ordinal);var ranked=new List<Reservation>();var accepted=new List<Reservation>();
  foreach(var x in intents) {
   if(string.IsNullOrWhiteSpace(x.Id)||seen.Contains(x.Id)||x.At!=s.At||!Expert.ValidScope(x.Symbol,x.Side)||string.IsNullOrWhiteSpace(x.Opportunity)||string.IsNullOrWhiteSpace(x.Regime)||!Money(x.Margin)||x.Margin==0||!Money(x.StressLoss)||x.StressLoss==0||!x.NativeAffordable){rejected[x.Id]="invalid or unaffordable";continue;}
   if(!experts.TryGetValue(x.Donor,out var e)||!e.Verified||e.Profile!=x.Profile){rejected[x.Id]="unverified";continue;}
   var score=e.Score(s.At,x.Symbol,x.Side,x.Regime);
   if(score.Status!="positive"&&!(e.Incumbent&&score.Status!="negative")){rejected[x.Id]="no mature paired edge";continue;}
   ranked.Add(new(x,score));
  }
  var keys=s.Open.Select(x=>Key(x.Symbol,x.Side,x.Opportunity)).ToHashSet(StringComparer.Ordinal);
  double margin=s.UsedMargin,loss=s.OpenStressLoss;
  foreach(var a in ranked.OrderByDescending(x=>x.Edge.Status=="positive"?x.Edge.Lower:double.NegativeInfinity).ThenBy(x=>x.Intent.Donor,StringComparer.Ordinal).ThenBy(x=>x.Intent.Id,StringComparer.Ordinal)) {
   var x=a.Intent;var key=Key(x.Symbol,x.Side,x.Opportunity);
   if(keys.Contains(key)){rejected[x.Id]="duplicate opportunity";continue;}
   if(margin+x.Margin>s.Equity*.5){rejected[x.Id]="margin";continue;}
   if(loss+x.StressLoss>s.StressBudget){rejected[x.Id]="stress budget";continue;}
   margin+=x.Margin;loss+=x.StressLoss;keys.Add(key);accepted.Add(a);pending.Add(x.Id,a);seen.Add(x.Id);
  }
  last=s.At;return new(accepted,rejected);
 }}
 public void Reconcile(long at,IReadOnlyList<Settlement> receipts) {lock(gate) {
  if(at<last||at<reconciled||receipts.Count!=pending.Count||receipts.Select(x=>x.IntentId).Distinct(StringComparer.Ordinal).Count()!=receipts.Count||receipts.Any(x=>!pending.ContainsKey(x.IntentId)||x.Status is not ("filled" or "rejected" or "cancelled")))throw new InvalidOperationException("incomplete settlement");
  foreach(var r in receipts)if(r.Status=="filled")filled.Add(r.IntentId,pending[r.IntentId].Intent);
  pending.Clear();reconciled=at;
 }}
 public void Closed(long at,string intentId,string donor) {lock(gate) {
  if(at<last||at<reconciled||!filled.TryGetValue(intentId,out var x)||x.Donor!=donor)throw new InvalidOperationException("invalid close ownership");
  filled.Remove(intentId);reconciled=at;
 }}
}
