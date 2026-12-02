using System;
using System.Text.Json;
namespace Rizan.V5;

// Research foundation. All risk inputs are account-currency amounts, not lots.
// Does NOT execute or close positions. The caller must include existing positions,
// pending orders and reserved but unacknowledged exposure in each account snapshot.
public sealed record RiskConfig(double SoftDD=.20,double DefensiveDD=.30,double FreezeDD=.45,double HaltDD=.50,
 double MarginLimit=.50,double OpenRiskLimit=.10,double SingleBasketLimit=.025,double StressFactor=1.5,
 double MinimumFreeMarginFraction=.20,int MaxSnapshotAgeSeconds=5,int? MaxPositions=10){
 public void Validate(){
  if(!double.IsFinite(SoftDD)||!double.IsFinite(DefensiveDD)||!double.IsFinite(FreezeDD)||!double.IsFinite(HaltDD)||
     !(0<SoftDD&&SoftDD<DefensiveDD&&DefensiveDD<FreezeDD&&FreezeDD<HaltDD&&HaltDD<1)||
     !double.IsFinite(MarginLimit)||MarginLimit<=0||MarginLimit> .50||
     !double.IsFinite(OpenRiskLimit)||OpenRiskLimit<=0||OpenRiskLimit>=1||
     !double.IsFinite(SingleBasketLimit)||SingleBasketLimit<=0||SingleBasketLimit>OpenRiskLimit||
     !double.IsFinite(StressFactor)||StressFactor<1||
     !double.IsFinite(MinimumFreeMarginFraction)||MinimumFreeMarginFraction<0||MinimumFreeMarginFraction>=1||
     MaxSnapshotAgeSeconds<1||(MaxPositions.HasValue&&MaxPositions.Value<1))throw new ArgumentException("INVALID_RISK_CONFIG");
 }
}
public sealed record AccountSnapshot(DateTimeOffset At,double Balance,double Equity,double Margin,double OpenRisk,
 double ReservedMargin,double ReservedRisk,int Positions,int ReservedPositions,bool Reconciled,bool FeedHealthy,bool AllProtected);
public sealed record RiskRequest(double RequestedRisk,double RequestedMargin,int AdditionalPositions,bool BudgetEnvelope=false);
public sealed record RiskState(double Peak,double Drawdown,bool Halted,DateTimeOffset? LastAt);
public sealed record RiskDecision(bool Allowed,double Scale,string Reason,RiskState State);
public sealed class PortfolioRiskGovernor {
 readonly RiskConfig cfg;
 RiskState state=new(0,0,false,null);
 public RiskState State=>state;
 public PortfolioRiskGovernor(RiskConfig config){config.Validate();cfg=config;}
 static bool NonNegative(double v)=>double.IsFinite(v)&&v>=0;
 RiskDecision Deny(string reason)=>new(false,0,reason,state);
 public RiskDecision Evaluate(AccountSnapshot a,RiskRequest r,DateTimeOffset now){
  // Never use an out-of-order or future snapshot to alter the high-water mark.
  if(a.At>now||now-a.At>TimeSpan.FromSeconds(cfg.MaxSnapshotAgeSeconds)||
     (state.LastAt.HasValue&&a.At<state.LastAt.Value))return Deny("STALE_OR_NONMONOTONIC");
  if(!NonNegative(a.Balance)||!NonNegative(a.Equity)||!NonNegative(a.Margin)||!NonNegative(a.OpenRisk)||
     !NonNegative(a.ReservedMargin)||!NonNegative(a.ReservedRisk)||a.Positions<0||a.ReservedPositions<0)return Deny("INVALID_ACCOUNT");
  // Accept conservative observed equity even when reconciliation/feed fails.
  double peak=Math.Max(state.Peak,a.Equity);
  double dd=peak>0?Math.Clamp(1-a.Equity/peak,0,1):1;
  state=new(peak,dd,state.Halted||a.Equity<=0||dd>=cfg.HaltDD,a.At);
  if(state.Halted)return Deny("LATCHED_HALT");
  if(!a.Reconciled||!a.FeedHealthy||!a.AllProtected)return Deny("UNSAFE_STATE");
  if(!double.IsFinite(r.RequestedRisk)||r.RequestedRisk<=0||!double.IsFinite(r.RequestedMargin)||r.RequestedMargin<=0||
     r.AdditionalPositions<=0)return Deny("INVALID_REQUEST");
  if(cfg.MaxPositions.HasValue&&(long)a.Positions+a.ReservedPositions+r.AdditionalPositions>cfg.MaxPositions.Value)return Deny("POSITION_CAP");
  if(dd>=cfg.FreezeDD)return Deny("DD_FREEZE");
  double capital=Math.Min(a.Balance,a.Equity);
  if(capital<=0)return Deny("NO_CAPITAL");
  double currentMargin=a.Margin+a.ReservedMargin;
  double currentRisk=(a.OpenRisk+a.ReservedRisk)*cfg.StressFactor;
  double ddScale=dd<cfg.SoftDD?1:dd<cfg.DefensiveDD?.75:.35;
  double budgetScale=r.BudgetEnvelope?ddScale:1;
  double riskRoom=capital*cfg.OpenRiskLimit*budgetScale-currentRisk;
  double marginRoom=Math.Min(capital*cfg.MarginLimit*budgetScale-currentMargin,a.Equity*(1-cfg.MinimumFreeMarginFraction)-currentMargin);
  if(riskRoom<=0||marginRoom<=0)return Deny("RISK_OR_MARGIN_BUDGET");
  double factor=Math.Min(r.BudgetEnvelope?1:ddScale,Math.Min(cfg.SingleBasketLimit*capital*budgetScale/(cfg.StressFactor*r.RequestedRisk),
    Math.Min(riskRoom/(cfg.StressFactor*r.RequestedRisk),marginRoom/r.RequestedMargin)));
  if(!double.IsFinite(factor)||factor<=0)return Deny("NO_SIZE");
  return new(true,Math.Min(1,factor),factor<1?"REDUCED":"ALLOW",state);
 }
 // A snapshot can only resume the same config and account identity. This is an
 // in-memory policy checkpoint, NOT a durable broker or order recovery system.
 sealed record Snapshot(string Account,RiskConfig Config,RiskState State);
 public string Save(string account){
  if(string.IsNullOrWhiteSpace(account))throw new ArgumentException("ACCOUNT_ID");
  return JsonSerializer.Serialize(new Snapshot(account,cfg,state));
 }
 public void Restore(string data,string account,DateTimeOffset now){
  var p=JsonSerializer.Deserialize<Snapshot>(data)??throw new ArgumentException("SNAPSHOT");
  if(string.IsNullOrWhiteSpace(account)||p.Account!=account||p.Config!=cfg||p.State==null||
     !NonNegative(p.State.Peak)||!NonNegative(p.State.Drawdown)||p.State.Drawdown>1||
     (p.State.LastAt.HasValue&&p.State.LastAt.Value>now)||
     (!p.State.LastAt.HasValue&&(p.State.Peak!=0||p.State.Drawdown!=0||p.State.Halted))||
     (p.State.Drawdown>=cfg.HaltDD&&!p.State.Halted)||
     p.State.Peak<state.Peak||(state.Halted&&!p.State.Halted)||
     (state.LastAt.HasValue&&(!p.State.LastAt.HasValue||p.State.LastAt.Value<state.LastAt.Value)))
     throw new ArgumentException("SNAPSHOT_MISMATCH");
  state=p.State;
 }
}
