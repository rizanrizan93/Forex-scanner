using cAlgo.API;
using cAlgo.API.Internals;
using Rizan.F3m;

namespace Rizan.Research;

[Robot(TimeZone = TimeZones.UTC, AccessRights = AccessRights.None)]
public sealed class RizanF3mNativeSeedShadow : Robot
{
    [Parameter("EURUSD symbol", DefaultValue = "EURUSD")]
    public string EuroSymbol { get; set; } = "EURUSD";

    [Parameter("XAUUSD symbol", DefaultValue = "XAUUSD")]
    public string GoldSymbol { get; set; } = "XAUUSD";

    private BrokerSeedLifecycle? _seed;
    private BrokerMinuteClock? _clock;
    private Ticks? _euro, _gold;
    private bool _faulted;

    protected override void OnStart()
    {
        Run(() =>
        {
            if (Account.IsLive || IsBacktesting)
                throw new InvalidOperationException("DEMO_ACCOUNT_REQUIRED");

            var euro = Symbols.GetSymbol(EuroSymbol);
            var gold = Symbols.GetSymbol(GoldSymbol);
            if (euro is null || gold is null || euro.Name == gold.Name)
                throw new InvalidOperationException("BROKER_SYMBOL_MAPPING_INVALID");

            _seed = new();
            _clock = new(Utc(Server.TimeInUtc),
                (id, at) => (id == 0 ? euro : gold).MarketHours.IsOpened(at), _seed.Open, _seed.Close);
            _euro = MarketData.GetTicks(euro.Name);
            _gold = MarketData.GetTicks(gold.Name);
            _euro.Tick += OnEuro;
            _gold.Tick += OnGold;
            Timer.Start(TimeSpan.FromSeconds(1));
            Print("F3M_NATIVE_SEED_SHADOW_STARTED");
        });
    }

    private void OnEuro(TicksTickEventArgs args) => Receive(0, args.Ticks.LastTick);
    private void OnGold(TicksTickEventArgs args) => Receive(1, args.Ticks.LastTick);

    private void Receive(int id, Tick tick) => Run(() =>
        _clock!.Tick(id, Utc(tick.Time), tick.Bid, tick.Ask, Utc(Server.TimeInUtc)));

    protected override void OnTimer() => Run(() => _clock!.Advance(Utc(Server.TimeInUtc)));

    protected override void OnStop()
    {
        Timer.Stop();
        if (_euro is not null)
            _euro.Tick -= OnEuro;
        if (_gold is not null)
            _gold.Tick -= OnGold;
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
