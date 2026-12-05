"""Apply the research overlay to the exact CP56 native tree."""
import argparse
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent


def rewrite(path, replacements):
    source = path.read_text()
    for old, new in replacements:
        if source.count(old) != 1:
            raise ValueError(f"{path.name}: expected one anchor: {old[:110]}")
        source = source.replace(old, new)
    path.write_text(source)


def apply(tree):
    native = tree / "native_replay"
    rewrite(native / "SeedController.cs", [
        ("sealed class SeedController {", "sealed partial class SeedController {"),
        (" public void Manage(DateTime at){if(c==null||graduated!=null)return;",
         " public void Manage(DateTime at){if(UnifiedEnabled){ManageUnified(at);return;}if(c==null||graduated!=null)return;"),
    ])
    rewrite(native / "Replay.cs", [
        ("sealed class Simulation", "sealed partial class Simulation"),
        ('if(args.Length==1&&args[0]=="--filter-selftest")',
         'if(args.Length==1&&args[0]=="--unified-selftest"){UnifiedReplaySelfTest.Run();return;}\n'
         'if(args.Length==1&&args[0]=="--filter-selftest")'),
        (" public object Run(){\n  bool cp37Waiting", " public object Run(){\n  seed.ValidateUnifiedScope();\n  ConfigureUnifiedBasket();\n  bool cp37Waiting"),
        ("seed.Manage(host.Server.TimeInUtc);seed.Enter(at);if(seed.GrowthEnabled)",
         "seed.Manage(host.Server.TimeInUtc);if(seed.UnifiedEnabled)seed.EnterUnified(at,he,hx,ed,xd,"
         "ProposeUnifiedBasket(at,hx),CommitUnifiedBasket);"
         "else seed.Enter(at);if(seed.GrowthEnabled)"),
        ('if(V5ReplayGate.Enabled)File.WriteAllText(args[2]+".v5_gate.json",JsonSerializer.Serialize(engine.V5Audit()));',
         'if(V5ReplayGate.Enabled)File.WriteAllText(args[2]+".v5_gate.json",JsonSerializer.Serialize(engine.V5Audit()));'
         'if(engine.UnifiedAudit() is object unifiedAudit)File.WriteAllText(args[2]+".unified.json",JsonSerializer.Serialize(unifiedAudit));'),
        ("if(l.IsXau&&l.Basket!=null&&(!AdaptiveGrowthBrain.Enabled",
         "if(!seed.XauBasketEnabled&&l.IsXau&&l.Basket!=null&&(!AdaptiveGrowthBrain.Enabled"),
        (" public object? V5Audit()=>host.V5Gate?.Audit();",
         " public object? V5Audit()=>host.V5Gate?.Audit();\n public object? UnifiedAudit()=>seed.UnifiedAudit();"),
    ])
    rewrite(native / "ApiStubs.cs", [
        (" protected TradeResult ExecuteMarketOrder(TradeType side,string symbol,double volume,string label,double sl,double tp,string comment){",
         " internal double? UnifiedAbsoluteStop { get; set; }\n"
         " internal bool UnifiedMinimumRecovery { get; set; }\n"
         " protected TradeResult ExecuteMarketOrder(TradeType side,string symbol,double volume,string label,double sl,double tp,string comment){"),
        ("   v5SeedStop=(d>0?before.Ask:before.Bid)",
         "   v5SeedStop=UnifiedAbsoluteStop??((d>0?before.Ask:before.Bid)"),
        ("*before.PipSize;\n  }", "*before.PipSize);\n  }"),
        ("label,v5SeedStop,out var approvedVolume)", "label,v5SeedStop,out var approvedVolume,UnifiedMinimumRecovery)"),
    ])
    rewrite(native / "V5ReplayGate.cs", [
        ("double absoluteSeedStop,out double admittedVolume){",
         "double absoluteSeedStop,out double admittedVolume,bool minimumRecovery=false){"),
        ("   var proposal=new OrderProposal", """   if(minimumRecovery&&(!seed||authority.RiskState.Halted||pending!=0||a.Margin!=0||
       volume!=s.VolumeInUnitsMin||!SeedController.FitsMinimumRecovery(a.Equity,
           authority.RiskState.Peak,positions.Count,volume*costUnit,volume*(double)riskUnit)))
       return Deny("UNIFIED_MINIMUM_RECOVERY_BUDGET");
   var proposal=new OrderProposal"""),
        ("safeCapital*.5m:capital*.5m,1),growth);",
         "safeCapital*.5m:capital*.5m,1),growth||minimumRecovery);"),
    ])
    rewrite(tree / "source/PortfolioHost.cs", [
        ("    internal bool NoForeignExposure() => !PendingOrders.Any() && Positions.All(p=>",
         """#if REPLAY
    internal Func<long, bool>? UnifiedSeedOwner { get; set; }
#endif
    internal bool NoForeignExposure() => !PendingOrders.Any() && Positions.All(p=>
#if REPLAY
        (UnifiedSeedOwner?.Invoke(p.Id) == true && p.Label?.StartsWith("RZSEED|",StringComparison.Ordinal) == true) ||
#endif"""),
    ])
    robot = tree / "source/xau/RizanRobot.cs"
    text = robot.read_text()
    begin = text.index("        var side=s.Side==1 ? TradeType.Buy : TradeType.Sell;double entry=", text.index("    private void PrepareBasket"))
    end = text.index("        _state.LastSignalUtc=s.AtUtc;Changed();", begin)
    build = text[begin:end].replace("ExecutionContract", "executionContract").replace("        var b=FrozenCore.StartBasket", "        return FrozenCore.StartBasket")
    text = text[:begin] + "        var b=BuildPreparedBasket(s,now,ExecutionContract);\n" + text[end:]
    needle = "    private void QueueStage(int stage,double fill)"
    helper = """    private Basket? BuildPreparedBasket(Signal s, DateTime now, FrozenContract executionContract)
    {
""" + build + """    }
#if REPLAY
    internal double UnifiedChildUnits => Contract.ChildUnits;
    internal Basket? PreviewUnifiedBasket(Signal s, DateTime now)
    {
        if (!Symbol.MarketHours.IsOpened(now) || !EntryFamilies.ValidOrigin(s.Origin) ||
            now<_state.XauResumeUtc || Symbol.Ask-Symbol.Bid>1.5 ||
            (_state.XauDay==s.AtUtc.AddHours(7).Date && _state.XauDaySignals>=6))
            return null;
        var contract = EntryFamilies.XauContract(Contract with {
            RiskFraction=Math.Min(Contract.RiskFraction,RiskCap), Slip=.10, CommissionPerSide=.06
        },s.Origin,s.Side);
        return BuildPreparedBasket(s,now,contract);
    }
#endif
"""
    if text.count(needle) != 1:
        raise ValueError("XAU basket anchor mismatch")
    robot.write_text(text.replace(needle, helper + needle))
    for filename in ("UnifiedSeedReplay.cs", "UnifiedReplaySelfTest.cs", "UnifiedXauBasket.cs"):
        shutil.copy2(HERE / filename, native / filename)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tree", type=Path)
    apply(parser.parse_args().tree)
