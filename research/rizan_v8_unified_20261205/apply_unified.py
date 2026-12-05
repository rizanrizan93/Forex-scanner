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
        ('if(args.Length==1&&args[0]=="--filter-selftest")',
         'if(args.Length==1&&args[0]=="--unified-selftest"){UnifiedReplaySelfTest.Run();return;}\n'
         'if(args.Length==1&&args[0]=="--filter-selftest")'),
        (" public object Run(){\n  bool cp37Waiting", " public object Run(){\n  seed.ValidateUnifiedScope();\n  bool cp37Waiting"),
        ("seed.Manage(host.Server.TimeInUtc);seed.Enter(at);if(seed.GrowthEnabled)",
         "seed.Manage(host.Server.TimeInUtc);if(seed.UnifiedEnabled)seed.EnterUnified(at,he,hx,ed,xd);"
         "else seed.Enter(at);if(seed.GrowthEnabled)"),
        ('if(V5ReplayGate.Enabled)File.WriteAllText(args[2]+".v5_gate.json",JsonSerializer.Serialize(engine.V5Audit()));',
         'if(V5ReplayGate.Enabled)File.WriteAllText(args[2]+".v5_gate.json",JsonSerializer.Serialize(engine.V5Audit()));'
         'if(engine.UnifiedAudit() is object unifiedAudit)File.WriteAllText(args[2]+".unified.json",JsonSerializer.Serialize(unifiedAudit));'),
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
    for filename in ("UnifiedSeedReplay.cs", "UnifiedReplaySelfTest.cs"):
        shutil.copy2(HERE / filename, native / filename)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tree", type=Path)
    apply(parser.parse_args().tree)
