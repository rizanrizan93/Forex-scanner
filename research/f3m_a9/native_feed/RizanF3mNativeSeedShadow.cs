using cAlgo.API;
using cAlgo.API.Internals;
using Rizan.F3m;

namespace Rizan.Research;

[Robot(TimeZone = TimeZones.UTC, AccessRights = AccessRights.None)]
public sealed class RizanF3mNativeGrowthShadow : Robot
{
    [Parameter("EURUSD symbol", DefaultValue = "EURUSD")]
    public string EuroSymbol { get; set; } = "EURUSD";

    [Parameter("XAUUSD symbol", DefaultValue = "XAUUSD")]
    public string GoldSymbol { get; set; } = "XAUUSD";

    [Parameter("BTCUSD symbol", DefaultValue = "BTCUSD")]
    public string BitcoinSymbol { get; set; } = "BTCUSD";

    private BrokerGrowthShadow? _growth;
    private BrokerMinuteClock? _btcClock;
    private BrokerSeedLifecycle? _seed;
    private BrokerMinuteClock? _clock;
    private Ticks? _euro, _gold, _bitcoin;
    private bool _faulted;

    protected override void OnStart()
    {
        Run(() =>
        {
            if (Account.IsLive || IsBacktesting)
                throw new InvalidOperationException("DEMO_ACCOUNT_REQUIRED");

            var euro = Symbols.GetSymbol(EuroSymbol);
            var gold = Symbols.GetSymbol(GoldSymbol);
            var bitcoin = Symbols.GetSymbol(BitcoinSymbol);
            if (euro is null || gold is null || bitcoin is null ||
                new[] { euro.Name, gold.Name, bitcoin.Name }.Distinct(StringComparer.OrdinalIgnoreCase).Count() != 3)
                throw new InvalidOperationException("BROKER_SYMBOL_MAPPING_INVALID");

            _seed = new();
            _growth = new();
            var now = Utc(Server.TimeInUtc);
            _clock = new(now, (id, at) => (id == 0 ? euro : gold).MarketHours.IsOpened(at),
                (eur, xau, observed) =>
                {
                    _seed.Open(eur, xau, observed);
                    _growth.OpenEur(eur);
                },
                (eur, xau, observed) =>
                {
                    _seed.Close(eur, xau, observed);
                    _growth.CloseFx(eur, xau);
                });
            _btcClock = new(now, (id, at) => id == 0 && bitcoin.MarketHours.IsOpened(at),
                (_, _, _) => { }, (btc, _, _) => _growth.CloseBtc(btc));
            _euro = MarketData.GetTicks(euro.Name);
            _gold = MarketData.GetTicks(gold.Name);
            _bitcoin = MarketData.GetTicks(bitcoin.Name);
            _bitcoin.Tick += OnBitcoin;
            _euro.Tick += OnEuro;
            _gold.Tick += OnGold;
            Timer.Start(TimeSpan.FromSeconds(1));
            Print("F3M_NATIVE_SEED_SHADOW_STARTED");
        });
    }

    private void OnEuro(TicksTickEventArgs args) => Receive(0, args.Ticks.LastTick);
    private void OnGold(TicksTickEventArgs args) => Receive(1, args.Ticks.LastTick);

    private void OnBitcoin(TicksTickEventArgs args) => Run(() =>
    {
        var tick = args.Ticks.LastTick;
        _btcClock!.Tick(0, Utc(tick.Time), tick.Bid, tick.Ask, Utc(Server.TimeInUtc));
    });

    private void Receive(int id, Tick tick) => Run(() =>
        _clock!.Tick(id, Utc(tick.Time), tick.Bid, tick.Ask, Utc(Server.TimeInUtc)));

    protected override void OnTimer() => Run(() =>
    {
        var now = Utc(Server.TimeInUtc);
        _clock!.Advance(now);
        _btcClock!.Advance(now);
    });

    protected override void OnStop()
    {
        Timer.Stop();
        if (_euro is not null)
            _euro.Tick -= OnEuro;
        if (_gold is not null)
            _gold.Tick -= OnGold;
        if (_bitcoin is not null)
            _bitcoin.Tick -= OnBitcoin;
        if (_growth is { } growth)
            Print("F3M_NATIVE_GROWTH_SHADOW eurMinutes={0} xauMinutes={1} btcMinutes={2} eur={3} xauPrimary={4} xauDisplacement={5} xauSwingCandidates={6} btcCore={7} btcRouterCandidates={8} btcCompression={9}",
                growth.EurMinutes, growth.XauMinutes, growth.BtcMinutes, growth.EurSignals,
                growth.XauPrimary, growth.XauDisplacement, growth.XauSwingCandidates, growth.BtcCore,
                growth.BtcRouterCandidates, growth.BtcCompression);
        if (_seed is { } seed)
            Print("F3M_NATIVE_SEED_SHADOW minutes={0} raw={1} admitted={2} settled={3} pending={4}",
                seed.CompletedMinutes, seed.Raw, seed.Admitted, seed.Settled, seed.Pending);
    }

    private void Run(Action operation)
    {
        if (_faulted)
            return;
        try
        {
            operation();
        }
        catch (Exception error)
        {
            _faulted = true;
            Print("F3M_NATIVE_SEED_SHADOW_STOP {0}", error.Message);
            Stop();
        }
    }

    private static DateTime Utc(DateTime value) => DateTime.SpecifyKind(value, DateTimeKind.Utc);
}
