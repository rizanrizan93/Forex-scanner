#!/usr/bin/env python3
"""Compile the F3M host against cTrader without arming the legacy execution path."""
import argparse
from pathlib import Path


def apply(root):
    replay_context = root / "native_replay" / "NativeArmContext.cs"
    shared_context = root / "source" / "NativeArmContext.cs"
    host = root / "source" / "PortfolioHost.cs"
    risk = root / "native_replay" / "EarlyRiskPolicy.cs"
    shared_risk = root / "source" / risk.name
    sizing = risk.read_text()
    source = host.read_text()
    risk_anchor = "  double adaptive=AdaptiveGrowthBrain.Factor(symbol,at);"
    startup = "#if !REPLAY\n        if(!FrozenR3.Matches()"
    if sizing.count(risk_anchor) != 1 or source.count(startup) != 1 or shared_risk.exists():
        raise ValueError("Unexpected protected F3M trading host")
    anchor = "    internal void Dispatch(Action action)=>BeginInvokeOnMainThread(action);"
    if source.count(anchor) != 1 or shared_context.exists() or not replay_context.is_file():
        raise ValueError("Unexpected F3M source layout")
    bindings = """#if !REPLAY
    internal IEnumerable<HistoricalTrade> HistoryForLabel(string symbol, string label) =>
        History.Where(trade => trade.SymbolName == symbol && trade.Label == label);

    internal IEnumerable<HistoricalTrade> HistoryForBasket(string symbol, string prefix) =>
        History.Where(trade => trade.SymbolName == symbol &&
            trade.Label?.StartsWith(prefix, StringComparison.Ordinal) == true);
#endif
"""
    host.write_text(source.replace(anchor, bindings + anchor).replace(startup, """#if !REPLAY
        // This build still hosts the legacy native engines. F3M has no broker-driven
        // shadow coordinator attached here, so this package must never trade.
        if(EnableTrading){Print("F3M_BROKER_SELECTOR_NOT_CONNECTED");Stop();return;}
        if(!FrozenR3.Matches()"""))
    shared_risk.write_text(sizing.replace(risk_anchor, """#if REPLAY
  double adaptive=AdaptiveGrowthBrain.Factor(symbol,at);
#else
  if(global::NativeArmContext.GetSetting("RESEARCH_GROWTH_BRAIN")=="1")
   throw new InvalidOperationException("F3M_NATIVE_GROWTH_BRAIN_NOT_CONNECTED");
  const double adaptive=1;
#endif"""))
    risk.unlink()
    replay_context.rename(shared_context)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
