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
    internal static bool Growth => Mode is "growth" or "full" or "expand";
    internal static bool Seed => Mode is "full" or "expand";
    internal static void Validate()
    {
        if (Mode != null && !Growth)
            throw new InvalidOperationException("UNKNOWN_CP87_REPLAY_MODE");
    }
#else
    internal const bool Growth = false;
    internal const bool Seed = false;
#endif
}
''')
    rewrite(native / "Replay.cs", [
        ('string path=Environment.GetEnvironmentVariable("RESEARCH_PATH")??"A";',
         'MaxGrowthReplay.Validate();\nstring path=Environment.GetEnvironmentVariable("RESEARCH_PATH")??"A";'),
        ('profile.BtcBatchOrders>128', '!MaxGrowthReplay.Growth&&profile.BtcBatchOrders>128'),
        ('profile.BtcBatchMargin>.1', 'profile.BtcBatchMargin>(MaxGrowthReplay.Growth?1:.1)'),
        ('profile.XauRisk>1.65', '!MaxGrowthReplay.Growth&&profile.XauRisk>1.65'),
        ('profile.EurRisk>.8', '!MaxGrowthReplay.Growth&&profile.EurRisk>.8'),
        ('ResearchAdmissionAudit=host.ResearchAdmissionAudit(),',
         'ResearchAdmissionAudit=host.ResearchAdmissionAudit(),MaxGrowthDiagnostic=MaxGrowthReplay.Growth,'
         'MaxGrowthSeedDiagnostic=MaxGrowthReplay.Seed,'),
    ])
    rewrite(source / "PortfolioHost.cs", [
        ('        double peak=PortfolioGuardPeak;', '        if(MaxGrowthReplay.Growth)return double.PositiveInfinity;\n        double peak=PortfolioGuardPeak;'),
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
    rewrite(source / "eur/EurBatchExecution.cs", [
        ('double degear=peak>0', 'double degear=!MaxGrowthReplay.Growth&&peak>0'),
    ])
    rewrite(source / "BtcEngine.cs", [
        ('RP.C.BtcBatchOrders>128', '!MaxGrowthReplay.Growth&&RP.C.BtcBatchOrders>128'),
        ('BatchMarginFraction>.5', 'BatchMarginFraction>(MaxGrowthReplay.Growth?1:.5)'),
        ('EntryFamilies.IsAdded(state.EntryOrigin)?Math.Min(RP.C.BtcBatchMargin,.025):RP.C.BtcBatchMargin',
         'EntryFamilies.IsAdded(state.EntryOrigin)&&!MaxGrowthReplay.Growth?Math.Min(RP.C.BtcBatchMargin,.025):RP.C.BtcBatchMargin'),
    ])
    families = source / "EntryFamilies.cs"
    for value, count in ((".25", 3), (".5", 1)):
        text = families.read_text()
        token = f"MarginFraction=Math.Min(c.MarginFraction,{value})"
        if text.count(token) != count:
            raise ValueError(f"Expected {count} family margin bounds at {value}")
        families.write_text(text.replace(token, f"MarginFraction=MaxGrowthReplay.Growth?1:Math.Min(c.MarginFraction,{value})"))
    rewrite(native / "SeedController.cs", [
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
