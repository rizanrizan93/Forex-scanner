#!/usr/bin/env python3
"""Connect A4 completed XAU D1 to CP136A's actual historical wallet."""
import argparse
from pathlib import Path
import shutil


def replace(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"unexpected source near {before[:80]!r}")
    return source.replace(before, after, 1)


def apply(root):
    native = root / "native_replay"
    path = native / "SeedController.cs"
    code = path.read_text()
    code = replace(code, " readonly CaaeShadowSelector? caae;",
                   " readonly F3mHistoricalDailyInput? historicalDaily;\n"
                   " public bool CaaeEnabled=>caae!=null;\n"
                   " public void FinishCaae()=>historicalDaily?.Dispose();\n"
                   " readonly CaaeShadowSelector? caae;")
    code = replace(code, "  bool next=caae.Advance(", "  historicalDaily?.Advance(host.Server.TimeInUtc);\n"
                   "  bool next=caae.Advance(")
    code = replace(code, "  if(!string.IsNullOrEmpty(shadowRoot)){",
                   '  var dailyXau=global::NativeArmContext.GetSetting("RESEARCH_F3M_CAAE_XAU");\n'
                   "  if(!string.IsNullOrEmpty(shadowRoot)&&!string.IsNullOrEmpty(dailyXau))\n"
                   '   throw new InvalidOperationException("Select one CAAE history input");\n'
                   "  if(!string.IsNullOrEmpty(shadowRoot)||!string.IsNullOrEmpty(dailyXau)){")
    code = replace(code,
                   "   caae=new CaaeShadowSelector(shadowRoot,new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc));\n",
                   "   var start=new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc);\n"
                   "   if(!string.IsNullOrEmpty(dailyXau)){\n"
                   "    historicalDaily=new F3mHistoricalDailyInput(dailyXau);\n"
                   "    caae=new CaaeShadowSelector(historicalDaily.Feed,start);\n"
                   "   }else caae=new CaaeShadowSelector(shadowRoot!,start);\n")
    replay = native / "Replay.cs"
    replay_code = replace(replay.read_text(),
                          '  if(global::NativeArmContext.GetSetting("RESEARCH_CAAE_SHADOW") is {Length:>0})',
                          "  if(seed.CaaeEnabled)")
    replay_code = replace(replay_code, "  var result=FinishHistoricalReplay(historicalCutoff);\n"
                          "  lifecycle=Lifecycle.Completed;\n  return result;",
                          "  try{\n"
                          "   var result=FinishHistoricalReplay(historicalCutoff);\n"
                          "   lifecycle=Lifecycle.Completed;\n"
                          "   return result;\n"
                          "  }finally{seed.FinishCaae();}")
    path.write_text(code)
    replay.write_text(replay_code)
    shutil.copyfile(Path(__file__).with_name("F3mHistoricalDailyInput.cs"),
                    native / "F3mHistoricalDailyInput.cs")
    print("A7 causal daily feed connected to the historical CP136A wallet")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
