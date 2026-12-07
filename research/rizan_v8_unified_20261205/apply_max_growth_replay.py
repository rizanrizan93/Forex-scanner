"""Apply the CP87 opt-in diagnostic only to the pinned V4 replay build tree."""

import argparse
from pathlib import Path

from apply_unified import rewrite


def apply(root):
    source = root / "source"
    native = root / "native_replay"
    (source / "MaxGrowthReplay.cs").write_text('''using System;
namespace Rizan.Portfolio;

internal static class MaxGrowthReplay
{
#if REPLAY
    static readonly string? Mode = Environment.GetEnvironmentVariable("RESEARCH_CP87_MAX_GROWTH");
    internal static bool Selective => Mode == "selective";
    internal static bool Growth => Mode is "growth" or "full" or "expand" or "full-regime";
    internal static bool Seed => Mode is "full" or "expand" or "full-regime";
    internal static bool RemoveCapitalHandoff => Mode == "full-regime";
    internal static int KnownMarginRejections { get; private set; }
    internal static void Reset() => KnownMarginRejections = 0;
    internal static void Validate()
    {
        if (Mode != null && !Growth && !Selective)
            throw new InvalidOperationException("UNKNOWN_CP87_REPLAY_MODE");
    }
#else
    internal const bool Selective = false;
    internal const bool Growth = false;
    internal const bool Seed = false;
    internal const bool RemoveCapitalHandoff = false;
#endif
    internal static double SelectiveRisk(double baseline, double reference, double equity, double peak)
    {
#if REPLAY
        if (Selective && double.IsFinite(baseline) && baseline > 0 && double.IsFinite(peak) && peak > 0 &&
            double.IsFinite(equity) && equity > 0 && double.IsFinite(reference) && reference > 0)
        {
            double multiplier = double.Parse(Environment.GetEnvironmentVariable("RESEARCH_CP89_RISK_MULTIPLIER") ?? "1", System.Globalization.CultureInfo.InvariantCulture);
            if (!double.IsFinite(multiplier) || multiplier < 1 || multiplier > 2)
                throw new InvalidOperationException("CP89_INVALID_MULTIPLIER");
            double drawdown = Math.Max(0, 1 - equity / peak);
            return baseline * (1 + (multiplier - 1) * Math.Clamp(1 - drawdown / .15, 0, 1));
        }
#endif
        return baseline;
    }
    internal static bool RejectsOnKnownMargin(bool success, bool hasPosition, string error)
    {
#if REPLAY
        if ((Growth || Selective) && !success && !hasPosition && error == "BROKER_MARGIN")
        {
            KnownMarginRejections++;
            return true;
        }
#endif
        return false;
    }
}
''')
    rewrite(native / "Replay.cs", [
        ('string path=Environment.GetEnvironmentVariable("RESEARCH_PATH")??"A";',
         'MaxGrowthReplay.Validate();\nstring path=Environment.GetEnvironmentVariable("RESEARCH_PATH")??"A";'),
        ('profile.BtcBatchOrders>128', '!MaxGrowthReplay.Growth&&profile.BtcBatchOrders>128'),
        ('profile.BtcBatchMargin>.1', 'profile.BtcBatchMargin>(MaxGrowthReplay.Growth?1:.1)'),
        ('profile.XauRisk>1.65', '!MaxGrowthReplay.Growth&&profile.XauRisk>1.65'),
        ('profile.EurRisk>.8', '!MaxGrowthReplay.Growth&&profile.EurRisk>.8'),
        ('ReplaySizing.Reset();var scenario=', 'ReplaySizing.Reset();MaxGrowthReplay.Reset();var scenario='),
        ('ResearchAdmissionAudit=host.ResearchAdmissionAudit(),',
         'ResearchAdmissionAudit=host.ResearchAdmissionAudit(),MaxGrowthDiagnostic=MaxGrowthReplay.Growth,'
         'MaxGrowthSeedDiagnostic=MaxGrowthReplay.Seed,MaxGrowthMarginRejects=MaxGrowthReplay.KnownMarginRejections,'
         'MaxGrowthCapitalHandoffRemoved=MaxGrowthReplay.RemoveCapitalHandoff,MaxGrowthSelective=MaxGrowthReplay.Selective,'),
    ])
    rewrite(source / "PortfolioHost.cs", [
        ('        double peak=PortfolioGuardPeak;', '        if(MaxGrowthReplay.Growth)return double.PositiveInfinity;\n        double peak=PortfolioGuardPeak;'),
        ('return MacroDirection.CapRisk(reference,peak,Math.Min(reference*PortfolioRiskPercent/100,Math.Max(reference*.03,.5*cushion)));',
         'return MaxGrowthReplay.SelectiveRisk(MacroDirection.CapRisk(reference,peak,Math.Min(reference*PortfolioRiskPercent/100,Math.Max(reference*.03,.5*cushion))),reference,Account.Equity,peak);'),
        ('        double nominal=reference*PortfolioRiskPercent/100;',
         '        if(MaxGrowthReplay.Growth)return double.PositiveInfinity;\n        double nominal=reference*PortfolioRiskPercent/100;'),
        ('margin+q*value*price*.0005<=reference*(side>0?.95:.30)',
         '(MaxGrowthReplay.Growth||margin+q*value*price*.0005<=reference*(side>0?.95:.30))'),
    ])
    host = source / "PortfolioHost.cs"
    text = host.read_text()
    anchor = "if(!ResearchAdmissionOpen())return 0;"
    if text.count(anchor) != 2:
        raise ValueError("Expected two portfolio admission points")
    host.write_text(text.replace(anchor, "if(!MaxGrowthReplay.Growth&&!ResearchAdmissionOpen())return 0;"))
    rewrite(source / "ResearchParams.cs", [
        ('BalanceStepUsd=C.XauStep', 'BalanceStepUsd=C.XauStep,MarginFraction=MaxGrowthReplay.Growth?1:c.MarginFraction'),
        ('InitialFraction=C.EurInitial', 'InitialFraction=C.EurInitial,MarginFraction=MaxGrowthReplay.Growth?1:c.MarginFraction'),
    ])
    for name in ("xau", "eur"):
        file = source / name / "FrozenCore.cs"
        rewrite(file, [
            ('if(c.Symbol=="XAUUSD") count=', 'if(!MaxGrowthReplay.Growth&&c.Symbol=="XAUUSD") count='),
            ('double degear=c.Symbol=="EURUSD"', 'double degear=!MaxGrowthReplay.Growth&&c.Symbol=="EURUSD"'),
        ])
        rewrite(source / name / "RizanRobot.cs", [
            ('        if(!trade.IsSuccessful||trade.Position==null){Quarantine("BATCH_ORDER_RESULT_UNCERTAIN_OR_REJECTED:"+trade.Error);return;}',
             '''        if(MaxGrowthReplay.RejectsOnKnownMargin(trade.IsSuccessful,trade.Position!=null,trade.Error))
        {
            ClearPending();CancelQueue();_status="MODELED_MARGIN_REJECTED_NO_FILL";Changed();Persist();return;
        }
        if(!trade.IsSuccessful||trade.Position==null){Quarantine("BATCH_ORDER_RESULT_UNCERTAIN_OR_REJECTED:"+trade.Error);return;}'''),
        ])
    rewrite(source / "eur/EurBatchExecution.cs", [
        ('double degear=peak>0', 'double degear=!MaxGrowthReplay.Growth&&peak>0'),
    ])
    rewrite(source / "BtcEngine.cs", [
        ('RP.C.BtcBatchOrders>128', '!MaxGrowthReplay.Growth&&RP.C.BtcBatchOrders>128'),
        ('BatchMarginFraction>.5', 'BatchMarginFraction>(MaxGrowthReplay.Growth?1:.5)'),
        ('EntryFamilies.IsAdded(state.EntryOrigin)?Math.Min(RP.C.BtcBatchMargin,.025):RP.C.BtcBatchMargin',
         'EntryFamilies.IsAdded(state.EntryOrigin)&&!MaxGrowthReplay.Growth?Math.Min(RP.C.BtcBatchMargin,.025):RP.C.BtcBatchMargin'),
        ('        if(!result.IsSuccessful||result.Position==null){state.Fault=true;throw new Exception("BTC_ORDER_NOT_CONFIRMED");}',
         '''        if(MaxGrowthReplay.RejectsOnKnownMargin(result.IsSuccessful,result.Position!=null,result.Error))
        {state.Sending=false;state.BatchActive=false;Save();return true;}
        if(!result.IsSuccessful||result.Position==null){state.Fault=true;throw new Exception("BTC_ORDER_NOT_CONFIRMED");}'''),
        ('        if(!result.IsSuccessful||result.Position==null){state.Fault=true;Save();throw new InvalidOperationException("BTC_BATCH_ORDER_UNCONFIRMED");}',
         '''        if(MaxGrowthReplay.RejectsOnKnownMargin(result.IsSuccessful,result.Position!=null,result.Error))
        {state.Sending=false;CancelResearchQueue();return;}
        if(!result.IsSuccessful||result.Position==null){state.Fault=true;Save();throw new InvalidOperationException("BTC_BATCH_ORDER_UNCONFIRMED");}'''),
    ])
    families = source / "EntryFamilies.cs"
    for value, count in ((".25", 3), (".5", 1)):
        text = families.read_text()
        token = f"MarginFraction=Math.Min(c.MarginFraction,{value})"
        if text.count(token) != count:
            raise ValueError(f"Expected {count} family margin bounds at {value}")
        families.write_text(text.replace(token, f"MarginFraction=MaxGrowthReplay.Growth?1:Math.Min(c.MarginFraction,{value})"))
    rewrite(native / "SeedController.cs", [
        ('double Goal=>c!.HandoffEquity>100?c.HandoffEquity:Thresholds[c.Threshold];',
         'double Goal=>MaxGrowthReplay.RemoveCapitalHandoff?0:c!.HandoffEquity>100?c.HandoffEquity:Thresholds[c.Threshold];'),
        ('if(host.Account.Balance>=Goal&&host.Account.Equity>=Goal)',
         'if(host.Account.Balance>=Goal&&host.Account.Equity>=Goal&&host.Account.Balance>0&&host.Account.Equity>0)'),
        ('if(dd>=.6||host.Account.Balance<=0)', 'if(!MaxGrowthReplay.Seed&&dd>=.6||host.Account.Balance<=0)'),
        ('if(count>=Days[c.Day])', 'if(!MaxGrowthReplay.Seed&&count>=Days[c.Day])'),
        ('if(c.GuardStart>0&&peak>0', 'if(!MaxGrowthReplay.Seed&&c.GuardStart>0&&peak>0'),
        ('double units=sym.NormalizeVolumeInUnits((1-c.EntrySizingBuffer)',
         'double marginFraction=MaxGrowthReplay.Seed?1:.5;\n   double units=sym.NormalizeVolumeInUnits((1-(MaxGrowthReplay.Seed?0:c.EntrySizingBuffer))'),
        ('reference*.5/(marginUnit+.5*entryCost)', 'reference*marginFraction/(marginUnit+marginFraction*entryCost)'),
        ('host.Account.Margin>host.Account.Equity*.5+1e-8', 'host.Account.Margin>host.Account.Equity*marginFraction+1e-8'),
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    apply(parser.parse_args().root)
