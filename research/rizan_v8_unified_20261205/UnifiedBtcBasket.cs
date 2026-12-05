using cAlgo.API;
using Rizan.Portfolio;

sealed partial class Simulation
{
    readonly HashSet<long> unifiedBtcBasketTimes = new();

    void ConfigureUnifiedBtcBasket()
    {
        seed.BtcBasketPending = () => host.Btc?.ResearchBatchQueued == true;
        seed.OwnsBtcBasketOrder = OwnsUnifiedBtcOrder;
        seed.IsCurrentBtcBasketOrder = (symbol, label) =>
            OwnsUnifiedBtcOrder(symbol, label) && host.Btc!.OwnsUnifiedBtcOrder(label);
    }

    bool OwnsUnifiedBtcOrder(string symbol, string label)
    {
        if (symbol != "BTCUSD" || !label.StartsWith(BtcEngine.Prefix + "|", StringComparison.Ordinal))
            return false;
        var fields = label.Split('|');
        return fields.Length >= 2 && long.TryParse(fields[1], out var ticks) &&
            unifiedBtcBasketTimes.Contains(ticks);
    }

    UnifiedTradeIntent? ProposeUnifiedBtcBasket(DateTime at, bool btcMarket)
    {
        if (!seed.BtcBasketEnabled || !btcMarket || host.Btc is not BtcEngine engine ||
            !bt.TryGetValue(at, out var signal) || !BtcResearchFilter.Allow(signal))
            return null;
        var decision = host.Server.TimeInUtc;
        var draft = engine.PreviewUnifiedBtcBasket(signal, decision);
        if (draft == null)
            return null;
        var (entry, distance, targetDistance, expiry, units) = draft.Value;
        var symbol = host.Symbols.GetSymbol("BTCUSD");
        var geometry = new SeedGeometry(entry, entry - signal.Side * distance,
            entry + signal.Side * targetDistance, expiry, distance + .0012 * entry,
            symbol.Ask - symbol.Bid, signal.Side);
        return new(new(2, 0), 0, 0, 0, 0, at, decision, geometry,
            symbol.GetEstimatedMargin(signal.Side > 0 ? TradeType.Buy : TradeType.Sell, units),
            units * geometry.PerRisk * 1.5, units, 0, 0, BtcBasket: true);
    }

    bool CommitUnifiedNativeBasket(UnifiedTradeIntent intent)
    {
        if (intent.XauBasket)
            return CommitUnifiedBasket(intent);
        if (intent.EurBasket)
            return CommitUnifiedEurBasket(intent);
        var engine = host.Btc!;
        var decision = host.Server.TimeInUtc;
        if (!bt.TryGetValue(intent.SignalTime, out var signal) ||
            engine.PreviewUnifiedBtcBasket(signal, decision) == null)
            return false;
        unifiedBtcBasketTimes.Add(signal.At.Ticks);
        int before = host.Requests;
        engine.Enter(signal, decision);
        return host.Requests > before;
    }
}
