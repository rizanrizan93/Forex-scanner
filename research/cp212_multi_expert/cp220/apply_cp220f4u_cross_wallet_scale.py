#!/usr/bin/env python3
"""Isolate a paired donor-scale check inside the F4E fallback."""

import argparse
from pathlib import Path


def apply(root):
    path = root / "native_replay/Cp220GrowthSelector.cs"
    source = path.read_text()

    def edit(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"Expected exactly one F4E anchor: {old[:110]}")
        source = source.replace(old, new, 1)

    edit(" static (string Mode,Score[] Evidence,string? Pair) CrossWalletBest(",
         """ static bool ComparableWalletScale(double first,double second)=>
  double.IsFinite(first)&&double.IsFinite(second)&&first>0&&second>0&&
  Math.Min(first,second)>=Math.Max(first,second)*.5;

 static (string Mode,Score[] Evidence,string? Pair) CrossWalletBest(""")
    edit("""                                       s.StartS<wallet*.25||s.StartS>wallet*4))continue;
     double distance=scores.Sum""",
         """                                       s.StartS<wallet*.25||s.StartS>wallet*4))continue;
     // Relative growth requires comparable native sizing on both fee paths.
     if(!ComparableWalletScale(scores[0].StartN,scores[1].StartN)||
        !ComparableWalletScale(scores[0].StartS,scores[1].StartS))continue;
     double distance=scores.Sum""")
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");',
         '''  T(ComparableWalletScale(100,110),"cross-wallet comparable donor scales");
  T(ComparableWalletScale(200,100),"cross-wallet exact scale boundary is symmetric");
  T(!ComparableWalletScale(100,200.01),"cross-wallet rejects distant donor scale");
  T(!ComparableWalletScale(440,1234),"cross-wallet rejects divergent stress scale");
  T(!ComparableWalletScale(0,100),"cross-wallet rejects zero wallet");
  T(!ComparableWalletScale(double.NaN,100),"cross-wallet rejects invalid wallet");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    path.write_text(source)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
