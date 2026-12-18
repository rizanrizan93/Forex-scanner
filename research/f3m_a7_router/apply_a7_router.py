#!/usr/bin/env python3
"""Enable an opt-in chronological shadow settlement for the original growth router."""
import argparse
from pathlib import Path
import shutil


def replace(code, old, new):
    if code.count(old) != 1:
        raise ValueError(f"unexpected source near {old[:90]!r}")
    return code.replace(old, new, 1)


def apply(root):
    native = root / "native_replay"
    path = native / "ResearchShadowRouter.cs"
    code = replace(path.read_text(), "static class ResearchShadowRouter {",
                   "static partial class ResearchShadowRouter {")
    code = replace(code, "        if(!Enabled)return candidates;",
                   "        if(!Enabled)return candidates;\n"
                   '        var stream=global::NativeArmContext.GetSetting("RESEARCH_F3M_ROUTER_STREAM")=="1"'
                   "?new GrowthTrialStream(data,btc):null;")
    code = replace(code, "            var at=group.Key;while",
                   "            var at=group.Key;stream?.Through(at);while")
    code = replace(code, "var v=hist.Where(y=>y.Closed<at)", "var v=(stream?.History(c.Origin)??hist).Where(y=>y.Closed<at)")
    code = replace(code, "                var outcome=Shadow(data,c,rg,btc);if(outcome!=null)hist.Add(outcome);",
                   "                if(stream!=null)stream.Open(c,rg);\n"
                   "                else{var outcome=Shadow(data,c,rg,btc);if(outcome!=null)hist.Add(outcome);}")
    path.write_text(code)
    shutil.copyfile(Path(__file__).with_name("F3mGrowthTrialStream.cs"),
                    native / "F3mGrowthTrialStream.cs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
