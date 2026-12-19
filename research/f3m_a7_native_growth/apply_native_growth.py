#!/usr/bin/env python3
"""Install original growth streams after the A7 chronological router."""
import argparse
from pathlib import Path
import shutil


def replace(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError(f"unexpected historical source near {anchor[:100]!r}")
    return source.replace(anchor, replacement, 1)


def install_wallet_inputs(native):
    path = native / "F3mHistoricalSeedInput.cs"
    code = replace(path.read_text(), "    public void Close()", '''    public IReadOnlyList<SeedPoint> Collect(DateTime start, DateTime end)
    {
        if (lastRequest != default || pending.HasValue || end <= start)
            throw new InvalidOperationException("Invalid historical seed collection");
        var result = new List<SeedPoint>();
        while (NextAt < end)
        {
            var at = NextAt;
            var points = OpenNext(at);
            if (at >= start) result.AddRange(points);
            Close();
        }
        lastRequest = end;
        return result;
    }

    public void Close()''')
    path.write_text(code)

    path = native / "SeedController.cs"
    code = replace(path.read_text(), "public SeedController(Host host,double friction,Action<HistoricalTrade> record)",
                   "public SeedController(Host host,double friction,Action<HistoricalTrade> record,IReadOnlyList<SeedPoint>? generatedSeeds=null)")
    code = replace(code, '  string root=global::NativeArmContext.GetSetting("SEED_DATA")', '''  if(generatedSeeds!=null){
   if(c.Base!=40057||c.Modules==null||c.HandoffGate!="off"||(Universes[c.Universe]&4)!=0)
    throw new InvalidOperationException("Generated seeds require the original CP117 EUR/XAU modules");
   foreach(var point in generatedSeeds){
    if(!MatchesSeedPolicy(point.At,point.Symbol,point.Side,point.Trend))continue;
    ValidateSeed(point.Symbol,point.Symbol,point.Trend,point.Atr);
    if(!tape.TryGetValue(point.At,out var group))tape.Add(point.At,group=new());
    group.Add(point);
   }
   foreach(var group in tape.Values)group.Sort((a,b)=>a.Symbol.CompareTo(b.Symbol));
   return;
  }
  string root=global::NativeArmContext.GetSetting("SEED_DATA")''')
    path.write_text(code)

    path = native / "Replay.cs"
    code = replace(path.read_text(), "Data b,Dictionary<DateTime,BtcSignal> tb){bd=b;bt=tb;",
                   "Data b,Dictionary<DateTime,BtcSignal> tb,IReadOnlyList<SeedPoint>? generatedSeeds=null){bd=b;bt=tb;")
    code = replace(code, '1,0,1,"SEED"));});addon=new(', '1,0,1,"SEED"));},generatedSeeds);addon=new(')
    path.write_text(code)

    path = native / "F3mHistoricalWallets.cs"
    code = replace(path.read_text(), "    F3mWalletArm[] Arms);", "    F3mWalletArm[] Arms, string? NativeSeedInput = null);")
    code = replace(code, "        Dictionary<DateTime, BtcSignal> Btc);",
                   "        Dictionary<DateTime, BtcSignal> Btc, Dictionary<DateTime, BtcSignal>? BtcCompression = null,\n"
                   "        IReadOnlyList<SeedPoint>? Seeds = null);")
    code = replace(code, '"CP220F4_SHADOW_CAPITAL", "RESEARCH_COST", "RESEARCH_CAAE_SHADOW"',
                   '"CP220F4_SHADOW_CAPITAL", "RESEARCH_COST", "RESEARCH_CAAE_SHADOW", "RESEARCH_F3M_CAAE_XAU"')
    code = replace(code, "var tapes = BuildTapes(manifest.Start, commonSettings, xau, eur, btc, output);",
                   "var tapes = BuildTapes(manifest, commonSettings, xau, eur, btc, output);")
    code = replace(code, "static MarketTapes BuildTapes(int start,", "static MarketTapes BuildTapes(F3mWalletManifest manifest,")
    code = replace(code, """            Period.StartYear = start;
            var rows = btc.Rows.Select""", """            Period.StartYear = manifest.Start;
            if (manifest.NativeSeedInput is string seedPath)
            {
                if (settings.ContainsKey("SEED_DATA"))
                    throw new InvalidDataException("Native historical wallets require generated seeds only");
                var btcCandidates = F3mNativeBtcTape.Generate(btc.Rows);
                var (primary, extra) = F3mNativeXauTape.Build(xau);
                using var seeds = new F3mHistoricalSeedInput(seedPath);
                var generated = seeds.Collect(new DateTime(manifest.Start, 1, 1, 0, 0, 0, DateTimeKind.Utc),
                    new DateTime(manifest.End + 1, 1, 1, 0, 0, 0, DateTimeKind.Utc));
                tapes = new MarketTapes(primary, extra, F3mNativeWalletGrowth.Eur(eur),
                    F3mNativeBtcTape.Select(btc, btcCandidates), btcCandidates.Compression, generated);
                return;
            }
            var rows = btc.Rows.Select""")
    code = replace(code, "ResearchBtc.MergeCompression(btcTape, ResearchBtc.Compression(btc))",
                   "ResearchBtc.MergeCompression(btcTape, tapes.BtcCompression ?? ResearchBtc.Compression(btc))")
    code = replace(code, "new Simulation(scenario, xau, eur, xauTape, eurTape, btc, btcTape);",
                   "new Simulation(scenario, xau, eur, xauTape, eurTape, btc, btcTape, tapes.Seeds);")
    path.write_text(code)


def apply(root):
    native = root / "native_replay"
    path = native / "Replay.cs"
    source = path.read_text()
    anchor = 'if(args.Length>0&&args[0]=="--f3m-a3-receipt")'
    source = replace(source, anchor, 'if(args.Length==3&&args[0]=="--f3m-native-btc-growth")'
                     '{F3mNativeBtcTape.Qualify(args[1],int.Parse(args[2]));return;}\n'
                     'if(args.Length==3&&args[0]=="--f3m-native-xau-growth")'
                     '{F3mNativeXauTape.Qualify(args[1],int.Parse(args[2]));return;}\n' + anchor)
    start = source.index("var cache=global::NativeArmContext.GetSetting(\"BTC_SIGNAL_CACHE\");")
    tail = "btape=ResearchBtc.Attach(bdata,btape,args[2],args.Length>3&&args[3]==\"btc_export\");"
    end = source.index(tail, start) + len(tail)
    original = source[start:end]
    original = original.replace("var btape=", "btape=", 1)
    source = source[:start] + '''bool incrementalBtc=NativeArmContext.GetSetting("RESEARCH_F3M_NATIVE_BTC_GROWTH")=="1";
F3mNativeBtcTape.Candidates? btcCandidates=null;
Dictionary<DateTime,BtcSignal> btape;
if(incrementalBtc){
 if(NativeArmContext.GetSetting("BTC_SIGNAL_CACHE")!=null)
  throw new InvalidOperationException("BTC incremental growth requires minute inputs");
 btcCandidates=F3mNativeBtcTape.Generate(bdata.Rows);
 btape=F3mNativeBtcTape.Select(bdata,btcCandidates);
}else{
 ''' + original + "\n}\n" + source[end:]
    source = replace(source, "var btcCompression=ResearchBtc.Compression(bdata);",
                     "var btcCompression=btcCandidates?.Compression??ResearchBtc.Compression(bdata);")
    source = replace(source, "var xtape=Data.XauTape(xdata);xtape=ResearchXau.Attach(xtape,ResearchXau.Generate(xdata),args[2]);",
                     'var (xauPrimary,xauExtra)=NativeArmContext.GetSetting("RESEARCH_F3M_NATIVE_XAU_GROWTH")=="1"'
                     '?F3mNativeXauTape.Build(xdata):(Data.XauTape(xdata),ResearchXau.Generate(xdata));'
                     'var xtape=ResearchXau.Attach(xauPrimary,xauExtra,args[2]);')
    shared = (Path(__file__).with_name("F3mGrowthRecords.cs")).read_text()
    for definition in shared.splitlines():
        if definition.startswith(("record struct Row(", "record SignalPoint(")):
            source = replace(source, definition + "\n", "")
    path.write_text(source)

    router = native / "ResearchShadowRouter.cs"
    code = router.read_text()
    if "static partial class ResearchShadowRouter {" not in code:
        raise ValueError("Chronological growth router must be applied before the native growth patch")
    declaration = next(line for line in shared.splitlines() if "internal sealed record Candidate(" in line)
    router.write_text(replace(code, declaration + "\n", ""))
    install_wallet_inputs(native)
    for name in ("F3mGrowthRecords.cs", "F3mGrowthBars.cs", "F3mBtcGrowth.cs", "F3mNativeBtcTape.cs",
                 "F3mXauBase.cs", "F3mXauSwing.cs", "F3mNativeXauTape.cs", "F3mNativeWalletGrowth.cs"):
        shutil.copyfile(Path(__file__).with_name(name), native / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
