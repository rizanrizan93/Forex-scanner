using cAlgo.API;
using Rizan.Portfolio;
using X = Rizan.Portfolio.Xau;

sealed partial class Simulation
{
    Leg? unifiedXauLeg;
    (DateTime Available, int Regime)[]? xauRegimes;
    UnifiedXauEdge? xauEdge;
    UnifiedXauD1Context? xauD1;
    UnifiedXauVintageContext? xauVintage;
    (DateTime Available, int Regime)[]? xauEurConfirmation;
    int xauEurCursor, lastEurRegime;
    int xauRegimeCursor;
    int currentXauRegime;
    readonly HashSet<long> unifiedXauBasketTimes = new();

    void ConfigureUnifiedBasket()
    {
        if (!seed.XauBasketEnabled)
            return;
        if (MacroDirection.Enabled || CP34BExecution.FullRecovered)
            throw new InvalidOperationException("UNIFIED_XAU_SCOPE");
        unifiedXauLeg = legs.Single(l => l.IsXau);
        seed.XauBasketBusy = () => unifiedXauLeg.Basket != null || unifiedXauLeg.Acks.Count != 0;
        seed.XauBasketPending = () => unifiedXauLeg.Acks.Count != 0 ||
            (unifiedXauLeg.Basket != null && (int)unifiedXauLeg.Basket.QueueStage >= 0) ||
            !string.IsNullOrEmpty((string)unifiedXauLeg.State.PendingLabel);
        seed.OwnsXauBasketOrder = OwnsXauBasketOrder;
        seed.IsCurrentXauBasketOrder = IsCurrentXauBasketOrder;
        host.UnifiedSeedOwner = seed.OwnsSeedPosition;
        if (seed.BtcBasketEnabled)
            ConfigureUnifiedBtcBasket();
        if (seed.EurBasketEnabled)
            ConfigureUnifiedEurBasket();
        if (seed.XauRegimeEnabled)
            xauRegimes = AdaptiveGrowthBrain.UnifiedMarketHistory(xd);
        if (seed.IntermarketXauEnabled)
            xauEurConfirmation = AdaptiveGrowthBrain.UnifiedMarketHistory(ed);
        if (seed.XauVintageEnabled)
        {
            string context = Environment.GetEnvironmentVariable("RESEARCH_XAU_VINTAGE_CONTEXT")
                ?? throw new InvalidOperationException("Verified XAU vintage context is required");
            xauVintage = new(File.ReadLines(context));
        }
        if (seed.D1RecoveryContext)
            xauD1 = new(xd.Rows);
        if (seed.XauEdgeEnabled)
            xauEdge = new(AdaptiveGrowthBrain.UnifiedXauEvidence(xd, xt, xauRegimes!),
                seed.PooledRegimeEnabled || seed.QualifiedXauIntake);
    }

    bool OwnsXauBasketOrder(string symbol, string label)
    {
        var leg = unifiedXauLeg;
        if (leg == null || symbol != leg.Symbol ||
            !label.StartsWith(leg.Prefix + "|", StringComparison.Ordinal))
            return false;
        var fields = label.Split('|');
        return fields.Length >= 4 && long.TryParse(fields[1], out var ticks) &&
            unifiedXauBasketTimes.Contains(ticks);
    }

    bool IsCurrentXauBasketOrder(string symbol, string label)
    {
        var leg = unifiedXauLeg;
        if (leg == null || symbol != leg.Symbol)
            return false;
        var basket = (X.Basket?)(leg.Basket ?? leg.Tracked);
        if (basket == null)
            return false;
        long ticks = ((DateTime)basket.AtUtc).Ticks;
        return label.StartsWith(FormattableString.Invariant($"{leg.Prefix}|{ticks}|"), StringComparison.Ordinal);
    }

    UnifiedTradeIntent? ProposeUnifiedBasket(DateTime at, bool xauMarket)
    {
        var leg = unifiedXauLeg;
        if (seed.XauOffControl || leg == null || !xauMarket || leg.Basket != null || leg.Acks.Count != 0 ||
            (bool)leg.State.Quarantined || host.Positions.Any(p => p.SymbolName == leg.Symbol))
            return null;
        if (!xt.Signals.TryGetValue(at, out var point))
            return null;

        var signal = (X.Signal)point.Signal;
        var decision = host.Server.TimeInUtc;
        if (signal.AtUtc > decision || decision >= at.AddMinutes(1) ||
            at <= (DateTime)leg.State.LastSignalUtc || at <= (DateTime)leg.State.LastRealExitUtc)
            return null;

        if (xauD1 != null && signal.Origin == EntryFamilies.Incumbent)
        {
            bool d1Eligible = signal.Side > 0 && xauD1.Allowed(decision);
            seed.RecordD1GrowthAdmission(d1Eligible);
            if (!d1Eligible)
                return null;
        }

        bool vintageIncumbent = xauVintage != null && signal.Origin == EntryFamilies.Incumbent;
        if (vintageIncumbent)
        {
            bool admitted = xauVintage!.TryDirection(at, signal.Side, seed.XauVintageCalendar, out _);
            seed.RecordXauVintageAdmission(admitted);
            if (!admitted)
                return null;
        }

        bool fromPool = false;
        if (xauRegimes != null)
        {
            while (xauRegimeCursor < xauRegimes.Length && xauRegimes[xauRegimeCursor].Available <= decision)
                currentXauRegime = xauRegimes[xauRegimeCursor++].Regime;
            bool followsTrend = currentXauRegime == signal.Side;
            var key = new UnifiedXauEdge.Key(signal.Origin, signal.Side, currentXauRegime);
            bool allowed = seed.QualifiedXauIntake
                ? xauEdge!.Qualified(key, decision, out fromPool)
                : xauEdge?.Allows(key, decision, followsTrend, out fromPool) ?? followsTrend;
            if (fromPool && xauEurConfirmation != null)
            {
                while (xauEurCursor < xauEurConfirmation.Length &&
                    xauEurConfirmation[xauEurCursor].Available <= decision)
                    lastEurRegime = xauEurConfirmation[xauEurCursor++].Regime;
                if (lastEurRegime != signal.Side)
                {
                    seed.RecordXauIntermarketReject();
                    return null;
                }
            }
            if (allowed && fromPool)
                seed.RecordXauPooledAdmission();
            if (allowed != followsTrend)
                seed.RecordXauEvidenceOverride(allowed);
            bool preserved = seed.PreserveV4SwingRouter && ResearchXau.IsRoutedSwing(signal.Origin);
            if (vintageIncumbent && seed.XauVintageConfirmation)
                seed.RecordXauVintagePriceVote(allowed);
            bool replacesPriceVote = vintageIncumbent && !seed.XauVintageConfirmation;
            if (!allowed && !preserved && !replacesPriceVote && !seed.Cp17bNativeIntake)
            {
                seed.RecordXauRegimeReject();
                return null;
            }
        }

        var robot = (X.RizanRobot)leg.Context;
        var basket = robot.PreviewUnifiedBasket(signal, decision);
        if (basket == null || basket.ExitUtc <= decision)
            return null;

        var symbol = host.Symbols.GetSymbol(leg.Symbol);
        double unit = robot.UnifiedChildUnits;
        double oneChildRisk = basket.InitialRiskAllocation / basket.InitialWanted;
        var gate = host.V5Gate!;
        if ((seed.NativeXauRecoveryEnabled || seed.StructuralMode) && xauEdge != null)
        {
            var (edge, matured) = xauEdge.RankAtRisk(
                new(signal.Origin, signal.Side, currentXauRegime),
                oneChildRisk / Math.Min(host.Account.Balance, host.Account.Equity));
            if (matured >= 16 && edge > 0)
            {
                if (seed.NativeXauRecoveryEnabled)
                    gate.QualifiedXauRecoveryUntil = at.AddMinutes(1);
                if (seed.StructuralMode)
                    gate.StructuralXauEvidenceUntil = at.AddMinutes(1);
            }
        }

        double cap = gate.Preflight(decision, host.Account, host.Positions, host.Symbols,
            host.PendingOrders.Count, leg.Symbol, basket.InitialWanted * unit,
            unit, oneChildRisk / unit, cfg.Cost);
        if (cap < symbol.VolumeInUnitsMin)
            return null;

        var geometry = new SeedGeometry(basket.Entry, basket.Stop, basket.Target, basket.ExitUtc,
            oneChildRisk, Math.Abs(symbol.Ask - symbol.Bid), signal.Side);
        var contract = new UnifiedXauEdge.Key(signal.Origin, signal.Side, currentXauRegime);
        double rankRisk = (cap / unit) * oneChildRisk / Math.Min(host.Account.Balance, host.Account.Equity);
        var (score, count) = seed.EvidenceRankEnabled && xauEdge != null
            ? fromPool ? xauEdge.RankPooledAtRisk(contract, rankRisk) : xauEdge.RankAtRisk(contract, rankRisk)
            : (0d, 0);
        return new(new(1, 0), 0, 0, 0, 0, at, decision, geometry,
            symbol.GetEstimatedMargin(signal.Side > 0 ? TradeType.Buy : TradeType.Sell, cap),
            (cap / unit) * oneChildRisk * 1.5, cap, score, count, XauBasket: true);
    }

    bool CommitUnifiedBasket(UnifiedTradeIntent intent)
    {
        var leg = unifiedXauLeg!;
        if (leg.Basket != null || leg.Acks.Count != 0 ||
            host.Positions.Any(p => p.SymbolName == leg.Symbol))
            return false;
        if (!xt.Signals.TryGetValue(intent.SignalTime, out var point))
            return false;
        var signal = (X.Signal)point.Signal;
        DateTime at = intent.SignalTime;
        UnifiedXauVintageContext.YieldMove move = new(-signal.Side, at);
        bool actualVintage = xauVintage != null && !seed.XauVintageConfirmation && signal.Origin == EntryFamilies.Incumbent;
        if (actualVintage && !xauVintage!.TryDirection(at, signal.Side, seed.XauVintageCalendar, out move))
            return false;
        double delta = actualVintage ? move.BasisPoints / 100d : move.BasisPoints;
        leg.Set("_snapshot", new X.ExternalSnapshot
        {
            ProducedUtc = at, CoverageFromUtc = at.AddMinutes(-30), CoverageToUtc = at.AddMinutes(495),
            ForexFactoryOk = true, BlsOk = true, Dgs10 = !actualVintage || signal.Side < 0 ? new() { Delta = delta, AvailableUtc = move.AvailableUtc } : null,
            Dfii10 = !actualVintage || signal.Side > 0 ? new() { Delta = delta, AvailableUtc = move.AvailableUtc } : null
        });
        leg.EntryBalance = host.Account.Balance;
        leg.Call("PrepareBasket", signal, host.Server.TimeInUtc);
        if (leg.Basket == null)
            return false;
        leg.Tracked = leg.Basket;
        unifiedXauBasketTimes.Add(at.Ticks);
        if (ResearchXau.AuditedOrigin(signal.Origin))
            seed.RecordRoutedSwingBasket(at, signal.Origin);
        return true;
    }
}
