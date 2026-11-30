using System;
using System.Collections.Generic;
using System.Linq;

namespace Rizan.Research;

// Pure research policy. It owns no orders and cannot liquidate existing positions.
// All observations must be UTC and available before the decision.
public enum EngineMode { Cash, Recovery, Growth }
public enum MarketRegime { Unknown, Bull, Bear, Range, VolatilityShock }
public enum Sleeve { Recovery, Growth }
public sealed record RouterConfig(double Goal=5000, int LookbackDays=180, int MinimumSamples=20,
    double Shrink=10, double DownsidePenalty=.5, double MinScore=0, double Hysteresis=.002,
    int ConfirmBars=3, int StaleHours=96, double SoftDrawdown=.25, double HardDrawdown=.55, double SoftRiskScale=.35);
public sealed record MarketObservation(DateTime ClosedUtc, DateTime AvailableUtc, MarketRegime Regime);
public sealed record ShadowOutcome(string Id, Sleeve Sleeve, DateTime ClosedUtc, DateTime AvailableUtc,
    double ReturnCost1, double ReturnCost2);
public sealed record AccountObservation(double Balance, double Equity, bool PositionsFlat, bool QueuesFlat, bool Settled, bool Healthy);
public sealed record RouterDecision(EngineMode Owner, EngineMode Requested, bool AllowRecoveryEntry,
    bool AllowGrowthEntry, bool DrainOnly, double RiskScale, bool HardPaused, string Reason,
    double Drawdown, double? RecoveryScore, double? GrowthScore);

public sealed class ReversibleRegimeRouter
{
    private readonly RouterConfig cfg;
    private readonly List<ShadowOutcome> outcomes = new();
    private readonly HashSet<string> ids = new(StringComparer.Ordinal);
    private EngineMode owner=EngineMode.Cash, requested=EngineMode.Cash, proposed=EngineMode.Cash;
    private int confirmations;
    private DateTime lastDecision=DateTime.MinValue, lastBar=DateTime.MinValue, lastPublish=DateTime.MinValue;
    private MarketObservation? lastMarket;
    private double peak;
    private bool paused;
    public ReversibleRegimeRouter(RouterConfig cfg, double startingEquity)
    {
        this.cfg=cfg;
        if(!double.IsFinite(startingEquity)||startingEquity<=0||!double.IsFinite(cfg.Goal)||cfg.Goal<=0||
           cfg.LookbackDays<1||cfg.MinimumSamples<1||!double.IsFinite(cfg.Shrink)||cfg.Shrink<0||
           !double.IsFinite(cfg.DownsidePenalty)||cfg.DownsidePenalty<0||!double.IsFinite(cfg.MinScore)||
           !double.IsFinite(cfg.Hysteresis)||cfg.Hysteresis<0||cfg.ConfirmBars<1||cfg.StaleHours<1||
           !double.IsFinite(cfg.SoftDrawdown)||!double.IsFinite(cfg.HardDrawdown)||cfg.SoftDrawdown<=0||
           cfg.HardDrawdown<=cfg.SoftDrawdown||cfg.HardDrawdown>=.6||!double.IsFinite(cfg.SoftRiskScale)||
           cfg.SoftRiskScale<=0||cfg.SoftRiskScale>1)throw new ArgumentException("INVALID_ROUTER_CONFIG");
        peak=startingEquity;
    }
    private static void Utc(DateTime t){if(t.Kind!=DateTimeKind.Utc)throw new ArgumentException("UTC_REQUIRED");}
    public void ObserveShadow(DateTime now, ShadowOutcome x)
    {
        Utc(now);Utc(x.ClosedUtc);Utc(x.AvailableUtc);
        if(now<lastDecision||x.ClosedUtc>x.AvailableUtc||x.AvailableUtc>now||string.IsNullOrWhiteSpace(x.Id)||
           !Enum.IsDefined(x.Sleeve)||!double.IsFinite(x.ReturnCost1)||!double.IsFinite(x.ReturnCost2)||
           x.ReturnCost1<=-1||x.ReturnCost2<=-1)throw new ArgumentException("INVALID_OR_FUTURE_SHADOW");
        if(!ids.Add(x.Id))throw new ArgumentException("DUPLICATE_SHADOW");
        outcomes.Add(x);
    }
    private double? Score(Sleeve sleeve,DateTime now)
    {
        var v=outcomes.Where(x=>x.Sleeve==sleeve&&x.AvailableUtc<now&&x.ClosedUtc>=now.AddDays(-cfg.LookbackDays)).ToArray();
        if(v.Length<cfg.MinimumSamples)return null;
        double Metric(Func<ShadowOutcome,double> f)
        {
            var z=v.Select(x=>Math.Log(1+f(x))).ToArray();double n=z.Length+cfg.Shrink;
            return z.Sum()/n-cfg.DownsidePenalty*Math.Sqrt(z.Sum(x=>Math.Min(0,x)*Math.Min(0,x))/n);
        }
        return Math.Min(Metric(x=>x.ReturnCost1),Metric(x=>x.ReturnCost2));
    }
    public RouterDecision Step(DateTime now,MarketObservation? market,AccountObservation a)
    {
        Utc(now);
        if(now<lastDecision)throw new ArgumentException("DECISION_CLOCK_REWIND");
        if(!double.IsFinite(a.Equity)||!double.IsFinite(a.Balance))throw new ArgumentException("INVALID_ACCOUNT");
        bool freshBar=false;
        if(market!=null)
        {
            Utc(market.ClosedUtc);Utc(market.AvailableUtc);
            if(market.ClosedUtc>market.AvailableUtc||market.AvailableUtc>=now||market.ClosedUtc<lastBar||market.AvailableUtc<lastPublish||
               !Enum.IsDefined(market.Regime))throw new ArgumentException("INVALID_OR_FUTURE_MARKET");
            if(market.ClosedUtc==lastBar&&lastMarket!=null&&market!=lastMarket)throw new ArgumentException("MUTATED_CLOSED_BAR");
            freshBar=market.ClosedUtc>lastBar;
            if(freshBar){lastBar=market.ClosedUtc;lastPublish=market.AvailableUtc;lastMarket=market;}
        }
        lastDecision=now;
        peak=Math.Max(peak,a.Equity);
        double dd=Math.Max(0,1-a.Equity/peak);
        if(a.Equity<=0||a.Balance<=0||dd>=cfg.HardDrawdown)paused=true;
        bool healthy=a.Healthy&&lastMarket!=null&&now-lastMarket.ClosedUtc<=TimeSpan.FromHours(cfg.StaleHours);
        double? r=Score(Sleeve.Recovery,now),g=Score(Sleeve.Growth,now);
        bool rOk=r.HasValue&&r.Value>cfg.MinScore;
        bool gOk=g.HasValue&&g.Value>cfg.MinScore&&Math.Min(a.Balance,a.Equity)>=cfg.Goal&&lastMarket?.Regime==MarketRegime.Bull;
        EngineMode next=EngineMode.Cash;
        if(rOk)next=EngineMode.Recovery;
        if(gOk&&(!rOk||g!.Value>r!.Value+cfg.Hysteresis||
            (owner==EngineMode.Growth&&g!.Value>=r!.Value-cfg.Hysteresis)))next=EngineMode.Growth;
        string reason="AWAIT_CONFIRMATION";
        bool emergency=paused||!healthy||lastMarket?.Regime==MarketRegime.VolatilityShock||lastMarket?.Regime==MarketRegime.Unknown;
        if(emergency)
        {
            requested=proposed=EngineMode.Cash;confirmations=0;
            reason=paused?"HARD_DD_LATCH":!healthy?"STALE_OR_UNHEALTHY":"MARKET_DEFENSIVE";
        }
        else if(freshBar)
        {
            if(next!=proposed){proposed=next;confirmations=1;}else confirmations++;
            if(confirmations>=cfg.ConfirmBars){requested=proposed;reason="CONFIRMED_REGIME";}
        }
        // No new entry into a sleeve that lost its edge, even before the exit confirms.
        // Existing positions continue to be managed by the owner until the account is flat.
        bool flat=a.PositionsFlat&&a.QueuesFlat&&a.Settled&&a.Healthy;
        if(flat&&owner!=requested){owner=requested;reason+=":FLAT_SWITCH";}
        bool drain=owner!=requested;
        double scale=dd>=cfg.SoftDrawdown?cfg.SoftRiskScale:1;
        bool allow=!emergency&&!drain&&flat;
        bool recovery=allow&&owner==EngineMode.Recovery&&rOk;
        bool growth=allow&&owner==EngineMode.Growth&&gOk;
        if(!recovery&&!growth)scale=0;
        return new(owner,requested,recovery,growth,drain,scale,paused,reason,dd,r,g);
    }
}
