#!/usr/bin/env python3
"""Add the opt-in historical wallet interleaver after apply_a7.py."""
import argparse
from pathlib import Path
import shutil


def apply(root):
    native = root / "native_replay"
    replay = native / "Replay.cs"
    source = replay.read_text()
    anchor = 'if(args.Length>0&&args[0]=="--f3m-a3-receipt")'
    if source.count(anchor) != 1:
        raise ValueError("Expected A6D command dispatcher")
    source = source.replace(anchor, 'if(args.Length==3&&args[0]=="--f3m-a7b-wallets")'
                            '{F3mHistoricalWallets.Run(args[1],args[2]);return;}\n' + anchor)
    start = source.index(" if(profile.BtcBatchOrders<")
    end = source.index("var scenario=new Scenario", start)
    statement_end = source.index(";\n", end) + 1
    profile_setup = source[start:end].strip()
    scenario = source[end:statement_end].removeprefix("var scenario=")
    source = (source[:start] + " var scenario=F3mHistoricalReplayProfile.Configure(profile,way,cost);"
              + source[statement_end:])
    start = source.index(" public object Run(){\n")
    end = source.index("  Initialize(cutoff);", start)
    feed = source[start:end].replace("public object Run()", "public F3mHistoricalMarketFeed CreateHistoricalFeed(out DateTime cutoff)")
    feed = feed.replace("  var cutoff=", "  cutoff=").replace("  var feed=new ", "  return new ")
    source = (source[:start] + feed + " }\n\n public object Run(){\n"
              + "  var feed=CreateHistoricalFeed(out var cutoff);\n" + source[end:])
    # Preserve source expressions exactly. Put independent statements on separate lines.
    profile_setup = profile_setup.replace(";", ";\n        ")
    (native / "F3mHistoricalReplayProfile.cs").write_text(
        "using Rizan.Portfolio;\n\n"
        "static class F3mHistoricalReplayProfile\n{\n"
        "    internal static Scenario Configure(AnnualCase profile, char way, double cost)\n"
        f"    {{\n        {profile_setup}return {scenario}\n    }}\n}}\n")
    shutil.copyfile(Path(__file__).with_name("F3mHistoricalWallets.cs"),
                    native / "F3mHistoricalWallets.cs")
    replay.write_text(source)
    print("A7B historical wallet interleaver installed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
