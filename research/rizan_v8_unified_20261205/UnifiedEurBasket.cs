using cAlgo.API;
using E = Rizan.Portfolio.Eur;

sealed partial class Simulation
{
    Leg? unifiedEurLeg;
    readonly HashSet<long> unifiedEurBasketTimes = new();

    void ConfigureUnifiedEurBasket()
    {
        var leg = legs.Single(l => !l.IsXau);
        unifiedEurLeg = leg;
        seed.EurBasketBusy = () => leg.Basket != null || leg.Acks.Count != 0;
        seed.EurBasketPending = () => leg.Acks.Count != 0 ||
            ((E.Basket?)leg.Basket)?.QueueStage >= 0 ||
            !string.IsNullOrEmpty((string)leg.State.PendingLabel);
        seed.OwnsEurBasketOrder = (symbol, label) =>
        {
            if (symbol != leg.Symbol || !label.StartsWith(leg.Prefix + "|", StringComparison.Ordinal))
                return false;
            var fields = label.Split('|');
            return fields.Length >= 4 && long.TryParse(fields[1], out var ticks) &&
                unifiedEurBasketTimes.Contains(ticks);
        };
        seed.IsCurrentEurBasketOrder = (symbol, label) =>
            symbol == leg.Symbol && (E.Basket?)(leg.Basket ?? leg.Tracked) is E.Basket basket &&
            label.StartsWith(FormattableString.Invariant($"{leg.Prefix}|{basket.AtUtc.Ticks}|"), StringComparison.Ordinal);
    }

    UnifiedTradeIntent? ProposeUnifiedEurBasket(DateTime at, bool eurMarket)
    {
        var leg = unifiedEurLeg;
        if (leg == null || !eurMarket || leg.Basket != null || leg.Acks.Count != 0 ||
            (bool)leg.State.Quarantined || host.Positions.Any(p => p.SymbolName == leg.Symbol))
            return null;
        if (!et.Signals.TryGetValue(at, out var point))
            return null;

        var signal = (E.Signal)point.Signal;
        var decision = host.Server.TimeInUtc;
        if (signal.AtUtc > decision || decision >= at.AddMinutes(1) ||
            at <= (DateTime)leg.State.LastSignalUtc || at <= (DateTime)leg.State.LastRealExitUtc)
            return null;

        var robot = (E.RizanRobot)leg.Context;
        var basket = robot.PreviewUnifiedEurBasket(signal, decision, point.Fast, point.Slow);
        if (basket == null || basket.ExitUtc <= decision)
            return null;
        var symbol = host.Symbols.GetSymbol(leg.Symbol);
        double unit = robot.UnifiedEurChildUnits;
        double risk = basket.InitialRiskAllocation / basket.InitialWanted;
        double cap = host.V5Gate!.Preflight(decision, host.Account, host.Positions, host.Symbols,
            host.PendingOrders.Count, leg.Symbol, basket.InitialWanted * unit, unit, risk / unit, cfg.Cost);
        if (cap < symbol.VolumeInUnitsMin)
            return null;

        var geometry = new SeedGeometry(basket.Entry, basket.Stop, basket.Target, basket.ExitUtc,
            risk, symbol.Ask - symbol.Bid, signal.Side);
        return new(new(0, 0), 0, 0, 0, 0, at, decision, geometry,
            symbol.GetEstimatedMargin(signal.Side > 0 ? TradeType.Buy : TradeType.Sell, cap),
            cap / unit * risk * 1.5, cap, 0, 0, EurBasket: true);
    }

    bool CommitUnifiedEurBasket(UnifiedTradeIntent intent)
    {
        var leg = unifiedEurLeg!;
        if (leg.Basket != null || leg.Acks.Count != 0 ||
            host.Positions.Any(p => p.SymbolName == leg.Symbol))
            return false;
        if (!et.Signals.TryGetValue(intent.SignalTime, out var point))
            return false;
        leg.State.Eur.Fast = point.Fast;
        leg.State.Eur.Slow = point.Slow;
        leg.EntryBalance = host.Account.Balance;
        leg.Call("PrepareBasket", point.Signal, host.Server.TimeInUtc);
        if (leg.Basket == null)
            return false;
        leg.Tracked = leg.Basket;
        unifiedEurBasketTimes.Add(intent.SignalTime.Ticks);
        return true;
    }
}
