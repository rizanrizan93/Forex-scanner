#!/usr/bin/env python3
"""Share immutable BTC indicators and one chronological CAAE price source."""
import argparse
from pathlib import Path

from apply_a7c import change


def apply(root):
    native = root / "native_replay"
    p = native / "BtcResearchFilter.cs"
    code = p.read_text()
    for key in ("h", "q"):
        code = change(code, f"public Dictionary<DateTime,EntryFamilies.Feature> {key}=new();",
                      f"public IReadOnlyDictionary<DateTime,EntryFamilies.Feature> {key}=new Dictionary<DateTime,EntryFamilies.Feature>();")
        code = change(code, f"static Dictionary<DateTime,EntryFamilies.Feature> {key} ",
                      f"static IReadOnlyDictionary<DateTime,EntryFamilies.Feature> {key} ")
    old = ''' internal static void Initialize(Data d){
  var rows=d.Rows.Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close)).ToList();
  h=EntryFamilies.Features(BtcCore.Aggregate(rows,60)).ToDictionary(f=>f.Bar.At.AddHours(1));
  q=EntryFamilies.Features(BtcCore.Aggregate(rows,240)).ToDictionary(f=>f.Bar.At.AddHours(4));
 }'''
    new = ''' internal sealed record Indicators(IReadOnlyDictionary<DateTime,EntryFamilies.Feature> Hourly,
    IReadOnlyDictionary<DateTime,EntryFamilies.Feature> FourHourly);
 internal static Indicators Prepare(Data data){
  var rows=data.Rows.Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close));
  var hourly=EntryFamilies.Features(BtcCore.Aggregate(rows,60)).ToDictionary(f=>f.Bar.At.AddHours(1));
  var fourHourly=EntryFamilies.Features(BtcCore.Aggregate(rows,240)).ToDictionary(f=>f.Bar.At.AddHours(4));
  return new(new System.Collections.ObjectModel.ReadOnlyDictionary<DateTime,EntryFamilies.Feature>(hourly),
             new System.Collections.ObjectModel.ReadOnlyDictionary<DateTime,EntryFamilies.Feature>(fourHourly));
 }
 internal static void Initialize(Data data)=>Initialize(Prepare(data));
 internal static void Initialize(Indicators indicators){h=indicators.Hourly;q=indicators.FourHourly;}'''
    p.write_text(change(code, old, new))

    p = native / "SeedController.cs"
    code = change(p.read_text(), "readonly F3mHistoricalDailyInput? historicalDaily;",
                  "readonly F3mHistoricalDailyInput? historicalDaily;\n readonly bool ownsDaily;")
    code = change(code, "public void FinishCaae()=>historicalDaily?.Dispose();",
                  "public void FinishCaae(){if(ownsDaily)historicalDaily?.Dispose();}")
    code = change(code, "historicalDaily?.Advance(host.Server.TimeInUtc);",
                  '''if(historicalDaily!=null&&(ownsDaily||historicalDaily.Feed.Watermark<host.Server.TimeInUtc))
   historicalDaily.Advance(host.Server.TimeInUtc);''')
    code = change(code, "IReadOnlyList<SeedPoint>? generatedSeeds=null){this.host=host;",
                  "IReadOnlyList<SeedPoint>? generatedSeeds=null,F3mHistoricalDailyInput? sharedDaily=null){this.host=host;")
    code = change(code, "historicalDaily=new F3mHistoricalDailyInput(dailyXau);",
                  "historicalDaily=sharedDaily??new F3mHistoricalDailyInput(dailyXau);ownsDaily=sharedDaily==null;")
    p.write_text(code)

    p = native / "Replay.cs"
    code = change(p.read_text(), "Action<DateTime,string,double>? evidence=null){",
                  "Action<DateTime,string,double>? evidence=null,F3mHistoricalDailyInput? sharedDaily=null){")
    code = change(code, "},generatedSeeds);addon=new", "},generatedSeeds,sharedDaily);addon=new")
    p.write_text(code)

    p = native / "F3mHistoricalWallets.cs"
    code = change(p.read_text(), "        var requested = manifest.Medium ?? Array.Empty<F3mWalletArm>();",
                  '''        var requested = manifest.Medium ?? Array.Empty<F3mWalletArm>();
        var indicatorSource = BtcResearchFilter.Prepare(btc);
        var dailyPaths = manifest.Arms.Concat(requested)
            .Select(arm => arm.Settings.GetValueOrDefault("RESEARCH_F3M_CAAE_XAU"))
            .Where(path => !string.IsNullOrEmpty(path)).Distinct(StringComparer.Ordinal).ToArray();
        if (dailyPaths.Length > 1)
            throw new InvalidDataException("Interleaved wallets require the same historical CAAE price source");
        using var sharedDaily = dailyPaths.Length == 0 ? null : new F3mHistoricalDailyInput(dailyPaths[0]!);''')
    code = change(code, "output, i, xau, eur, btc, tapes, callback);",
                  "output, i, xau, eur, btc, tapes, indicatorSource, sharedDaily, callback);")
    code = change(code, "mainWallets.Count, xau, eur, btc, tapes, medium: evidence);",
                  "mainWallets.Count, xau, eur, btc, tapes, indicatorSource, sharedDaily, medium: evidence);")
    code = change(code, "Data xau, Data eur, Data btc, MarketTapes tapes, Action<DateTime, string, double>? callback = null,",
                  "Data xau, Data eur, Data btc, MarketTapes tapes, BtcResearchFilter.Indicators indicators,\n"
                  "        F3mHistoricalDailyInput? sharedDaily, Action<DateTime, string, double>? callback = null,")
    code = change(code, "            BtcResearchFilter.Initialize(btc);", "            BtcResearchFilter.Initialize(indicators);")
    code = change(code, "tapes.Seeds, medium?.NewMedium(), callback);", "tapes.Seeds, medium?.NewMedium(), callback, sharedDaily);")
    p.write_text(code)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
