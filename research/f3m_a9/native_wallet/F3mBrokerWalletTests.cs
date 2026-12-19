using System.Globalization;

static class F3mBrokerWalletTests
{
    private sealed record Arm(NativeArmContext Context, Simulation Wallet);
    private static readonly DateTime At = new(2026, 1, 5, 9, 0, 0, DateTimeKind.Utc);

    public static void Run()
    {
        var plans = (from lane in Enumerable.Range(0, 3)
                     from capital in new[] { 100, 500, 2500 }
                     from cost in new[] { 1, 2 }
                     select (Group: lane, Capital: capital, Cost: cost)).ToArray();
        var isolated = plans.Select(plan =>
        {
            var arm = Create(plan.Capital, plan.Cost, plan.Group);
            return Enumerable.Range(0, 4).Select(step => Step(arm, step, plan.Group)).ToArray();
        }).ToArray();

        var mixed = plans.Select(plan => Create(plan.Capital, plan.Cost, plan.Group)).ToArray();
        for (int step = 0; step < 4; step++)
        for (int index = 0; index < mixed.Length; index++)
        {
            var actual = Step(mixed[index], step, plans[index].Group);
            Check(actual == isolated[index][step], "F3M_BROKER_SHADOW_INTERLEAVING_DRIFT");
        }

        Check(isolated.All(trace => trace[0].Positions == 1 && trace[1].Closed == 1),
            "F3M_BROKER_TEST_MUST_FILL_AND_CLOSE");
        Check(isolated.Any(trace => trace[1].Balance != trace[0].Balance), "F3M_BROKER_TEST_MUST_BOOK_CASH");
        Check(isolated[0][1] != isolated[1][1], "F3M_BROKER_TEST_MUST_ISOLATE_COSTS");

        var strict = Create(2500, 1, 0);
        strict.Context.Run(() =>
        {
            var q = new F3mBrokerWalletQuote(At, 1.1, 1.1001);
            var open = new F3mBrokerWalletOpening(At, At, null, q, null);
            Expect(() => strict.Wallet.OpenBrokerMinute(open with { Eur = q with { At = At.AddSeconds(1) } }),
                "F3M_INVALID_BROKER_WALLET_QUOTE");
        });

        CheckCoordinator();
        Console.WriteLine("PASS broker quote wallet: 18 scoped CP117 fixtures; virtual fills, stops, cash and interleaving");
    }

    private static void CheckCoordinator()
    {
        var shadows = new List<F3mBrokerShadowPortfolio.Shadow>();
        foreach (var mode in F3mShadowBook.Modes)
        foreach (var capital in F3mWalletEvidence.Capitals)
        foreach (var cost in new[] { 1, 2 })
        {
            var context = Context(capital, "coordinator-" + mode + "-" + capital + "-" + cost);
            shadows.Add(new(mode, capital, cost, context, receive => Construct(cost, receive)));
        }
        var primary = Context(100, "coordinator-primary");
        var portfolio = new F3mBrokerShadowPortfolio(At.Date, At.AddHours(1), shadows,
            primary, selector => Construct(1, medium: selector));
        var quote = new F3mBrokerWalletQuote(At, 1.1, 1.1001);
        var seed = new SeedPoint(At, 0, 1, 1 + (1010 << 8), .001, 1.0995);
        portfolio.OpenMinute(new(At, At, null, quote, null), new[] { seed });
        var tickTime = At.AddSeconds(2);
        portfolio.Tick("EURUSD", new(tickTime, 1.095, 1.0951), tickTime);
        portfolio.CloseMinute(At.AddMinutes(1));
        var next = At.AddMinutes(1);
        portfolio.OpenMinute(new(next, next, null, quote with { At = next }, null));

        var path = Path.GetTempFileName();
        try
        {
            portfolio.WriteEvidence(path);
            using var data = System.Text.Json.JsonDocument.Parse(File.ReadAllText(path));
            Check(data.RootElement.GetProperty("cohorts").EnumerateArray().Sum(cohort =>
                cohort.GetProperty("events").GetInt32()) > 0, "F3M_BROKER_SELECTOR_EVIDENCE_MISSING");
            Check(data.RootElement.GetProperty("unpublished").GetInt32() == 18,
                "F3M_BROKER_SELECTOR_SAME_MINUTE_EVIDENCE_LEAK");
            portfolio.CloseMinute(next.AddMinutes(1));
            var later = next.AddMinutes(1);
            portfolio.OpenMinute(new(later, later, null, quote with { At = later }, null));
            portfolio.WriteEvidence(path);
            using var nextDecision = System.Text.Json.JsonDocument.Parse(File.ReadAllText(path));
            Check(nextDecision.RootElement.GetProperty("cohorts").EnumerateArray().All(cohort =>
                cohort.GetProperty("events").GetInt32() >= 6), "F3M_BROKER_SELECTOR_PRIOR_MARK_NOT_DELIVERED");
        }
        finally { File.Delete(path); }
        Console.WriteLine("PASS portfolio coordinator: paired wallet evidence delivered; 18 same-boundary marks remained unpublished");
    }

    private static NativeArmContext Context(int capital, string id) => new(id, new Dictionary<string, string?>
    {
        ["CP220F4_REFERENCE_ONLY"] = "1",
        ["CP220F4_SHADOW_CAPITAL"] = capital.ToString(CultureInfo.InvariantCulture),
        ["RESEARCH_F3M_NATIVE_SEED"] = "broker-fixture",
    });

    private static Simulation Construct(int cost, Action<DateTime, string, double>? receive = null,
        Cp220GrowthSelector? medium = null)
    {
        Period.StartYear = At.Year;
        Rizan.Portfolio.ReplaySizing.Reset();
        Cp220Execution.Reset();
        SeedSettings.LastYear = At.Year;
        SeedSettings.Current = new SeedConfig(40057, 0, 0, 0, 0, 0, 0, 4, 0, 0,
            SeedOnly: true, HandoffEquity: 5000, Modules: new[] { new SeedModule(1010, 0, 0, 0, 0) });
        var scenario = new Scenario("broker-wallet-fixture", 200, cost, 0, false, 20.75, true, true, false, At.Year, false);
        return new Simulation(scenario, new(), new(), new(new(), new()), new(new(), new()), new(), new(),
            medium: medium, evidence: receive);
    }

    private static Arm Create(int capital, int cost, int group)
    {
        var context = Context(capital, $"BrokerFixture-{group}-{capital}-{cost}");
        Simulation? wallet = null;
        context.Run(() =>
        {
            wallet = Construct(cost);
            wallet.InitializeBrokerShadow(At.AddHours(1));
        });
        return new Arm(context, wallet!);
    }

    private static (double Balance, double Equity, double Margin, int Orders, int Positions, int Closed)
        Step(Arm arm, int step, int group)
    {
        (double Balance, double Equity, double Margin, int Orders, int Positions, int Closed) result = default;
        arm.Context.Run(() =>
        {
            var q = new F3mBrokerWalletQuote(At, 1.1, 1.1001);
            switch (step)
            {
                case 0:
                    var seed = new SeedPoint(At, 0, group == 1 ? -1 : 1, 1 + (1010 << 8), .001, group == 1 ? 1.1005 : 1.0995);
                    arm.Wallet.OpenBrokerMinute(new(At, At, null, q, null), new[] { seed });
                    break;
                case 1:
                    var observed = At.AddSeconds(2);
                    var bid = group == 0 ? 1.095 : 1.105;
                    arm.Wallet.AdvanceBrokerQuote("EURUSD", new(observed, bid, bid + .0001), observed);
                    break;
                case 2:
                    arm.Wallet.CloseBrokerMinute(At.AddMinutes(1));
                    break;
                case 3:
                    var next = At.AddMinutes(1);
                    arm.Wallet.OpenBrokerMinute(new(next, next, null, q with { At = next }, null));
                    arm.Wallet.CloseBrokerMinute(next.AddMinutes(1));
                    break;
            }
            result = arm.Wallet.BrokerWalletSnapshot();
        });
        return result;
    }

    private static void Check(bool value, string error)
    {
        if (!value)
            throw new InvalidOperationException(error);
    }

    private static void Expect(Action action, string error)
    {
        try { action(); }
        catch (ArgumentException caught) when (caught.Message == error) { return; }
        throw new InvalidOperationException($"Expected {error}");
    }
}
