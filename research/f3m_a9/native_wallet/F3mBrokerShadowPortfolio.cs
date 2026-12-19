// A single-threaded broker-event consumer. The primary wallet remains virtual.
// Incoming events must already be synchronized across broker symbols and certified.
sealed class F3mBrokerShadowPortfolio
{
    internal sealed record Shadow(string Mode, int Capital, int Cost, NativeArmContext Context,
        Func<Action<DateTime, string, double>, Simulation> Create);
    private sealed record Wallet(NativeArmContext Context, Simulation Simulation);

    private readonly Wallet[] _shadows;
    private readonly Wallet _primary;
    private readonly F3mWalletEvidence _evidence;
    private bool _faulted;

    internal F3mBrokerShadowPortfolio(DateTime birth, DateTime cutoff, IEnumerable<Shadow> definitions,
        NativeArmContext primaryContext, Func<Cp220GrowthSelector, Simulation> createPrimary)
    {
        var requested = definitions.ToArray();
        var required = (from mode in F3mShadowBook.Modes
                        from capital in F3mWalletEvidence.Capitals
                        from cost in new[] { 1, 2 }
                        select (mode, capital, cost)).ToHashSet();
        if (birth.Kind != DateTimeKind.Utc || cutoff.Kind != DateTimeKind.Utc || cutoff <= birth ||
            requested.Length != required.Count ||
            !required.SetEquals(requested.Select(spec => (spec.Mode, spec.Capital, spec.Cost))) ||
            requested.Select(spec => spec.Context.Id).Append(primaryContext.Id).Distinct(StringComparer.Ordinal).Count()
                != requested.Length + 1)
            throw new ArgumentException("F3M_BROKER_PORTFOLIO_WALLET_GRID");

        _evidence = new F3mWalletEvidence(birth);
        _shadows = requested.Select(spec => Initialize(spec.Context,
            () => spec.Create(_evidence.Receive(spec.Mode, spec.Capital, spec.Cost)), cutoff)).ToArray();
        _primary = Initialize(primaryContext, () => createPrimary(_evidence.NewMedium()), cutoff);
    }

    internal void OpenMinute(F3mBrokerWalletOpening opening, IEnumerable<SeedPoint>? seeds = null)
    {
        var snapshot = seeds?.ToArray();
        Run(() =>
        {
            // A later-observed close may already be queued. Certify only up to
            // this decision's logical minute, so neither it nor same-minute fills leak.
            _evidence.Certify(opening.Minute);
            Advance(wallet => wallet.OpenBrokerMinute(opening, snapshot));
        });
    }

    internal void Tick(string symbol, F3mBrokerWalletQuote tick, DateTime received) =>
        Run(() => Advance(wallet => wallet.AdvanceBrokerQuote(symbol, tick, received)));

    internal void CloseMinute(DateTime certified) =>
        Run(() => Advance(wallet => wallet.CloseBrokerMinute(certified)));

    internal void WriteEvidence(string path) => _evidence.WriteAudit(path);

    private static Wallet Initialize(NativeArmContext context, Func<Simulation> create, DateTime cutoff)
    {
        Simulation? simulation = null;
        context.Run(() =>
        {
            simulation = create();
            simulation.InitializeBrokerShadow(cutoff);
        });
        return new Wallet(context, simulation!);
    }

    private void Advance(Action<Simulation> apply)
    {
        _primary.Context.Run(() => apply(_primary.Simulation));
        foreach (var wallet in _shadows)
            wallet.Context.Run(() => apply(wallet.Simulation));
    }

    private void Run(Action action)
    {
        if (_faulted)
            throw new InvalidOperationException("F3M_BROKER_PORTFOLIO_FAULTED");
        try { action(); }
        catch
        {
            // Any partial frame poisons the complete set. No uncertified evidence
            // is subsequently published and no partially advanced wallet is reused.
            _faulted = true;
            throw;
        }
    }
}
