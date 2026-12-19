using System;
using System.Collections.Generic;
using System.Linq;
using cAlgo.API;

namespace Rizan.Research;

[Robot(TimeZone = TimeZones.UTC, AccessRights = AccessRights.None)]
public sealed class RizanF3mDemoContinuity : Robot
{
    [Parameter("XAUUSD symbol", DefaultValue = "XAUUSD")] public string Gold { get; set; } = "XAUUSD";
    [Parameter("EURUSD symbol", DefaultValue = "EURUSD")] public string Euro { get; set; } = "EURUSD";
    [Parameter("BTCUSD symbol", DefaultValue = "BTCUSD")] public string Bitcoin { get; set; } = "BTCUSD";
    private const string Key = "F3M market continuity v1";
    private readonly List<Subscription> _feeds = new();
    private ContinuitySnapshot? _state;
    private bool _ready;

    protected override void OnStart()
    {
        string broker = new string(Account.BrokerName.Where(char.IsLetterOrDigit).ToArray());
        if (Account.IsLive || IsBacktesting || !broker.Contains("FPMARKETS", StringComparison.OrdinalIgnoreCase))
        {
            Print("F3M_CONTINUITY STOP: requires FP Markets DEMO, local instance");
            Stop();
            return;
        }
        try
        {
            var symbols = new[] { Gold.Trim(), Euro.Trim(), Bitcoin.Trim() };
            var raw = LocalStorage.GetString(Key, LocalStorageScope.Instance);
            _state = ContinuitySnapshot.Open(raw, symbols, Server.TimeInUtc);
            foreach (var state in _state.Feeds)
                _feeds.Add(new Subscription(state, MarketData.GetTicks(state.Symbol),
                    MarketData.GetBars(TimeFrame.Minute, state.Symbol), () => Server.TimeInUtc));
            _ready = true;
            Persist();
            Print("F3M_CONTINUITY START {0}", raw == null ? "new state" : "restored state");
            Timer.Start(TimeSpan.FromSeconds(30));
        }
        catch (Exception ex)
        {
            _ready = false;
            Print("F3M_CONTINUITY SETUP_FAILED {0}", ex.GetType().Name);
            Stop();
        }
    }

    protected override void OnTimer()
    {
        if (!_ready) return;
        try
        {
            Persist();
            Print("F3M_CONTINUITY_SNAPSHOT {0}", _state!.Encode());
        }
        catch (Exception ex)
        {
            _ready = false;
            Print("F3M_CONTINUITY PERSIST_FAILED {0}", ex.GetType().Name);
            Stop();
        }
    }

    protected override void OnStop()
    {
        foreach (var f in _feeds) f.Dispose();
        if (!_ready) return;
        try
        {
            Persist();
            Print("F3M_CONTINUITY_FINAL {0}", _state!.Encode());
        }
        catch (Exception ex)
        {
            Print("F3M_CONTINUITY PERSIST_FAILED {0}", ex.GetType().Name);
        }
        _ready = false;
    }

    private void Persist()
    {
        LocalStorage.SetString(Key, _state!.Encode(), LocalStorageScope.Instance);
        LocalStorage.Flush(LocalStorageScope.Instance);
    }

    private sealed class Subscription : IDisposable
    {
        private readonly MarketContinuity _state;
        private readonly Ticks _ticks;
        private readonly Bars _bars;
        private readonly Func<DateTime> _clock;

        public Subscription(MarketContinuity state, Ticks ticks, Bars bars, Func<DateTime> clock)
        {
            _state = state;
            _ticks = ticks;
            _bars = bars;
            _clock = clock;
            _ticks.Tick += OnQuote;
            _bars.BarOpened += OnClosed;
        }

        private void OnQuote(TicksTickEventArgs args)
        {
            var t = args.Ticks.LastTick;
            _state.ObserveQuote(t.Time, _clock(), t.Bid, t.Ask);
        }

        private void OnClosed(BarOpenedEventArgs args)
        {
            var b = args.Bars;
            if (b.Count < 2) return;
            _state.ObserveBar(b.OpenTimes.Last(1), _clock(), b.OpenPrices.Last(1),
                b.HighPrices.Last(1), b.LowPrices.Last(1), b.ClosePrices.Last(1));
        }

        public void Dispose()
        {
            _ticks.Tick -= OnQuote;
            _bars.BarOpened -= OnClosed;
        }
    }
}
