using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using cAlgo.API;

namespace Rizan.Research;

[Robot(TimeZone = TimeZones.UTC, AccessRights = AccessRights.None)]
public sealed class RizanF3mDemoFeedProbe : Robot
{
    [Parameter("XAUUSD symbol", DefaultValue = "XAUUSD")]
    public string Gold { get; set; } = "XAUUSD";

    [Parameter("EURUSD symbol", DefaultValue = "EURUSD")]
    public string Euro { get; set; } = "EURUSD";

    [Parameter("BTCUSD symbol", DefaultValue = "BTCUSD")]
    public string Bitcoin { get; set; } = "BTCUSD";

    private readonly List<Feed> _feeds = new();
    private DateTime _started;
    private bool _completed;

    protected override void OnStart()
    {
        var broker = new string(Account.BrokerName.Where(char.IsLetterOrDigit).ToArray());
        if (Account.IsLive || IsBacktesting || !broker.Contains("FPMARKETS", StringComparison.OrdinalIgnoreCase))
        {
            Print("F3M_DEMO_FEED_PROBE STOPPED: requires an FP Markets DEMO instance");
            Stop();
            return;
        }

        var symbols = new[] { Gold.Trim(), Euro.Trim(), Bitcoin.Trim() };
        if (symbols.Any(string.IsNullOrWhiteSpace) || symbols.Distinct(StringComparer.OrdinalIgnoreCase).Count() != 3)
        {
            Print("F3M_DEMO_FEED_PROBE STOPPED: requires three distinct broker symbols");
            Stop();
            return;
        }

        _started = Server.TimeInUtc;
        try
        {
            foreach (string name in symbols)
                _feeds.Add(new Feed(name, MarketData.GetTicks(name), MarketData.GetBars(TimeFrame.Minute, name),
                    () => Server.TimeInUtc));
        }
        catch (Exception ex)
        {
            Print("F3M_DEMO_FEED_PROBE SYMBOL_SETUP_FAILED {0}", ex.GetType().Name);
            Stop();
            return;
        }

        Print("F3M_DEMO_FEED_PROBE STARTED: observing timestamped ticks and closed M1");
        Timer.Start(TimeSpan.FromMinutes(3));
    }

    protected override void OnTimer()
    {
        _completed = true;
        Stop();
    }

    protected override void OnStop()
    {
        var now = Server.TimeInUtc;
        foreach (var feed in _feeds)
            feed.Dispose();

        if (_started != default)
        {
            var report = new
            {
                classification = "FP_MARKETS_DEMO_CTRADER_ALGO_MARKET_PROBE",
                startUtc = _started,
                observedUtc = now,
                completed = _completed,
                symbols = _feeds.Select(feed => feed.Audit(now)),
            };
            Print("F3M_DEMO_FEED_PROBE_RESULT {0}", JsonSerializer.Serialize(report));
        }
    }

    private sealed class Feed : IDisposable
    {
        private readonly string _symbol;
        private readonly Ticks _ticks;
        private readonly Bars _bars;
        private readonly Func<DateTime> _observedUtc;
        private DateTime _latestTick, _latestClosed;
        private int _validTicks, _invalidQuotes, _lateTicks, _futureTicks;
        private int _closed, _closedRegressions, _invalidBoundaries, _missingMinutes;
        private double _spreadTotal, _maxSpread;

        internal Feed(string symbol, Ticks ticks, Bars bars, Func<DateTime> clock)
        {
            _symbol = symbol;
            _ticks = ticks;
            _bars = bars;
            _observedUtc = clock;
            _ticks.Tick += OnTick;
            _bars.BarOpened += OnBarOpened;
        }

        private void OnTick(TicksTickEventArgs args)
        {
            var tick = args.Ticks.LastTick;
            if (tick.Time > _observedUtc())
            {
                _futureTicks++;
                return;
            }

            if (tick.Time < _latestTick)
            {
                _lateTicks++;
                return;
            }

            if (!double.IsFinite(tick.Bid) || !double.IsFinite(tick.Ask) || tick.Bid <= 0 || tick.Ask < tick.Bid)
            {
                _invalidQuotes++;
                return;
            }

            double spread = tick.Ask - tick.Bid;
            _validTicks++;
            _latestTick = tick.Time;
            _spreadTotal += spread;
            _maxSpread = Math.Max(_maxSpread, spread);
        }

        private void OnBarOpened(BarOpenedEventArgs args)
        {
            if (args.Bars.Count < 2)
                return;

            var justClosed = args.Bars.OpenTimes.Last(1);
            if (justClosed.Ticks % TimeSpan.TicksPerMinute != 0 || justClosed.AddMinutes(1) > _observedUtc())
            {
                _invalidBoundaries++;
                return;
            }

            if (justClosed <= _latestClosed)
            {
                _closedRegressions++;
                return;
            }

            if (_latestClosed != default)
                _missingMinutes += (int)(justClosed - _latestClosed).TotalMinutes - 1;

            _closed++;
            _latestClosed = justClosed;
        }

        internal object Audit(DateTime now) => new
        {
            symbol = _symbol,
            ticks = _validTicks,
            invalidQuotes = _invalidQuotes,
            lateTicks = _lateTicks,
            futureTicks = _futureTicks,
            meanSpread = _validTicks == 0 ? (double?)null : _spreadTotal / _validTicks,
            maxSpread = _validTicks == 0 ? (double?)null : _maxSpread,
            latestTickAgeSeconds = _validTicks == 0 ? (double?)null : (now - _latestTick).TotalSeconds,
            closedM1 = _closed,
            closedRegressions = _closedRegressions,
            invalidClosedBoundaries = _invalidBoundaries,
            missingM1MinutesBetweenEvents = _missingMinutes,
        };

        public void Dispose()
        {
            _ticks.Tick -= OnTick;
            _bars.BarOpened -= OnBarOpened;
        }
    }
}
