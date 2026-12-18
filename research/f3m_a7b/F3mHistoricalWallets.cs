using System.Globalization;
using System.IO.Compression;
using System.Text.Json;
using Rizan.Portfolio;

sealed record F3mWalletArm(string Id, string Profile, Dictionary<string, string?> Settings);

sealed record F3mWalletManifest(string Xau, string Eur, string Btc, int Start, int End,
    F3mWalletArm[] Arms);

static class F3mHistoricalWallets
{
    sealed record MarketTapes(Tape XauCore, Tape XauExtra, Tape Eur,
        Dictionary<DateTime, BtcSignal> Btc);

    // Only wallet accounting and the CP136A-specific CAAE setting may differ.
    static readonly HashSet<string> WalletSettings = new(StringComparer.Ordinal)
    {
        "CP220F4_SHADOW_CAPITAL", "RESEARCH_COST", "RESEARCH_CAAE_SHADOW"
    };

    sealed class Wallet(NativeArmContext context, Simulation simulation,
        F3mHistoricalMarketFeed feed, string id, int index)
    {
        public F3mHistoricalMinute Next { get; private set; }

        public void Schedule(PriorityQueue<Wallet, (DateTime, int)> queue)
        {
            context.Run(() =>
            {
                if (!feed.TryTakeNext(simulation.HistoricalWalletIdle, out var minute)) return;
                Next = minute;
                queue.Enqueue(this, (minute.At, index));
            });
        }

        public void Advance() => context.Run(() => simulation.AdvanceMarket(Next));

        public void Finish(string output) => context.Run(() =>
        {
            var result = simulation.FinalizeReplay();
            AdaptiveGrowthBrain.Finish();
            using var file = File.Create(Path.Combine(output, id + ".json.gz"));
            using var compressed = new GZipStream(file, CompressionLevel.Fastest);
            JsonSerializer.Serialize(compressed, result);
        });
    }

    public static void Run(string manifestPath, string output)
    {
        var manifest = JsonSerializer.Deserialize<F3mWalletManifest>(File.ReadAllText(manifestPath))
            ?? throw new InvalidDataException("Missing wallet manifest");
        if (manifest.Arms.Length == 0 || manifest.Start > manifest.End
            || manifest.Arms.Select(arm => arm.Id).Distinct(StringComparer.Ordinal).Count() != manifest.Arms.Length)
            throw new InvalidDataException("Invalid historical wallet manifest");

        Directory.CreateDirectory(output);
        // All arms refer to the same market arrays. Only the cursor, donor
        // configuration, host and financial state belong to individual arms.
        var btc = Data.LoadBtc(manifest.Btc);
        var xau = Data.Load(manifest.Xau, true, manifest.End);
        var eur = Data.Load(manifest.Eur, false, manifest.End);
        var commonSettings = CommonSettings(manifest.Arms[0]);
        foreach (var arm in manifest.Arms)
            if (!commonSettings.OrderBy(x => x.Key, StringComparer.Ordinal).SequenceEqual(
                CommonSettings(arm).OrderBy(x => x.Key, StringComparer.Ordinal)))
                throw new InvalidDataException("Historical wallet market settings differ");
        NativeArmContext.RequireExplicitScope();
        var tapes = BuildTapes(manifest.Start, commonSettings, xau, eur, btc, output);

        var wallets = new List<Wallet>();
        var queue = new PriorityQueue<Wallet, (DateTime, int)>();
        for (int i = 0; i < manifest.Arms.Length; i++)
        {
            var wallet = Prepare(manifest, manifest.Arms[i], output, i, xau, eur, btc, tapes);
            wallets.Add(wallet);
            wallet.Schedule(queue);
        }

        long frames = 0;
        while (queue.TryDequeue(out var wallet, out _))
        {
            wallet.Advance();
            wallet.Schedule(queue);
            frames++;
        }
        foreach (var wallet in wallets) wallet.Finish(output);
        Console.WriteLine($"HISTORICAL_WALLETS {wallets.Count} FRAMES {frames}");
    }

    static Dictionary<string, string?> CommonSettings(F3mWalletArm arm) =>
        arm.Settings.Where(setting => !WalletSettings.Contains(setting.Key)).ToDictionary();

    static MarketTapes BuildTapes(int start, Dictionary<string, string?> settings,
        Data xau, Data eur, Data btc, string output)
    {
        if (settings.ContainsKey("BTC_SIGNAL_CACHE"))
            throw new InvalidDataException("External BTC signal cache is outside this comparison");
        var context = new NativeArmContext("shared-market", settings);
        MarketTapes? tapes = null;
        context.Run(() =>
        {
            Period.StartYear = start;
            var rows = btc.Rows.Select(row => new BtcBar(row.At, row.Open, row.High, row.Low, row.Close)).ToList();
            var btcTape = BtcCore.Signals(BtcCore.Aggregate(rows, 60), BtcCore.Aggregate(rows, 240));
            btcTape = ResearchBtc.Attach(btc, btcTape, Path.Combine(output, "market"), false);
            tapes = new MarketTapes(Data.XauTape(xau), ResearchXau.Generate(xau), Data.EurTape(eur), btcTape);
        });
        return tapes!;
    }

    static Wallet Prepare(F3mWalletManifest manifest, F3mWalletArm arm, string output, int index,
        Data xau, Data eur, Data btc, MarketTapes tapes)
    {
        if (string.IsNullOrWhiteSpace(arm.Id) || arm.Id.Any(c => !char.IsAsciiLetterOrDigit(c) && c != '-')
            || arm.Settings.GetValueOrDefault("CP220F4_REFERENCE_ONLY") != "1"
            || arm.Settings.ContainsKey("BTC_SIGNAL_CACHE"))
            throw new InvalidDataException("Invalid historical wallet settings");
        var context = new NativeArmContext(arm.Id, arm.Settings);
        Wallet? wallet = null;
        context.Run(() =>
        {
            BrokerCalendar.CloseHour = int.Parse(NativeArmContext.GetSetting("BTC_FRIDAY_CLOSE_UTC_HOUR")
                ?? "22", CultureInfo.InvariantCulture);
            Period.StartYear = manifest.Start;
            BtcResearchFilter.Initialize(btc);
            var path = Path.Combine(output, arm.Id);
            var xauTape = ResearchXau.Attach(tapes.XauCore, tapes.XauExtra, path);
            var eurTape = tapes.Eur;
            var btcTape = tapes.Btc;
            var profile = JsonSerializer.Deserialize<AnnualCase[]>(File.ReadAllText(arm.Profile))!.Single();
            if (profile.Year != manifest.Start || (profile.EndYear ?? profile.Year) != manifest.End)
                throw new InvalidDataException("Wallet profile window mismatch");
            var cost = double.Parse(NativeArmContext.GetSetting("RESEARCH_COST")!, CultureInfo.InvariantCulture);
            var scenario = F3mHistoricalReplayProfile.Configure(profile, 'B', cost);
            if (profile.AddBtcBullCompression)
                btcTape = ResearchBtc.MergeCompression(btcTape, ResearchBtc.Compression(btc));
            if (NativeBearAdmission.Enabled)
                throw new InvalidDataException("Use the frozen donor configuration for interleaving");
            AdaptiveGrowthBrain.Build(xau, eur, btc, xauTape, eurTape, btcTape, path, manifest.End);
            Cp220Execution.Reset();
            var simulation = new Simulation(scenario, xau, eur, xauTape, eurTape, btc, btcTape);
            var feed = simulation.CreateHistoricalFeed(out var cutoff);
            simulation.Initialize(cutoff);
            wallet = new Wallet(context, simulation, feed, arm.Id, index);
        });
        return wallet!;
    }
}
