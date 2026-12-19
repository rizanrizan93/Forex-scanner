using Rizan.F3m;

var first = new DateTime(2026, 12, 18, 10, 0, 0, DateTimeKind.Utc);
var next = first.AddMinutes(1);
var lifecycle = new BrokerSeedLifecycle();
var sequence = new List<(string Event, DateTime Observed)>();
BrokerMinuteClock clock = new(first.AddSeconds(-30), (_, _) => true,
    (eur, gold, observed) =>
    {
        if (sequence.Count == 0)
            Check(eur?.Bid == 1.2 && gold?.Bid == 2500, "first observations retained");
        sequence.Add(("open", observed));
        lifecycle.Open(eur, gold, observed);
    }, (eur, gold, observed) =>
    {
        Check(eur is { O: 1.2, H: 1.4, C: 1.4, L: 1.2 }, "OHLC derived from the correct ticks");
        Check(gold is { O: 2500, H: 2501 }, "peer OHLC separated");
        sequence.Add(("close", observed));
        lifecycle.Close(eur, gold, observed);
    });

clock.Tick(0, first.AddSeconds(-10), 1, 1.002, first.AddSeconds(-10));
clock.Tick(0, first, 1.2, 1.201, first);
clock.Tick(0, first.AddSeconds(1), 1.4, 1.401, first.AddSeconds(1));
Check(sequence.Count == 0, "wait for the other active symbol");
clock.Tick(1, first.AddSeconds(2), 2500, 2500.1, first.AddSeconds(2));
clock.Tick(1, first.AddSeconds(3), 2501, 2501.1, first.AddSeconds(3));
clock.Advance(next);
Check(sequence.Count == 1, "a timer alone cannot certify the prior minute");
clock.Tick(0, next.AddSeconds(1), 1.3, 1.301, next.AddSeconds(1));
Check(sequence.Count == 1, "one advancing symbol cannot certify the prior minute");
clock.Tick(1, next.AddSeconds(2), 2502, 2502.1, next.AddSeconds(2));
Check(sequence.SequenceEqual(new[]
{
    ("open", first.AddSeconds(2)), ("close", next.AddSeconds(2)), ("open", next.AddSeconds(2)),
}), "prior close is published before the next entry decision");
Check(lifecycle.CompletedMinutes == 1 && lifecycle.Pending == 0, "native lifecycle consumed the closed frame");
ExpectFault(() => clock.Tick(0, first.AddSeconds(53), 1.35, 1.351, next.AddSeconds(3)),
    "F3M_INVALID_BROKER_TICK");

var stalled = new BrokerMinuteClock(first.AddSeconds(-1), (_, _) => true,
    (_, _, _) => { }, (_, _, _) => throw new Exception("uncertified close"));
stalled.Tick(0, first, 1, 1.002, first);
stalled.Tick(1, first, 2500, 2500.1, first);
ExpectFault(() => stalled.Advance(next.AddSeconds(15)), "F3M_BROKER_WATERMARK_STALLED");

int singleMarketOpens = 0;
var session = new BrokerMinuteClock(first.AddSeconds(-1), (symbol, _) => symbol == 0,
    (eur, gold, _) =>
    {
        Check(eur.HasValue && !gold.HasValue, "closed venue produces no artificial bar");
        singleMarketOpens++;
    }, (_, _, _) => { });
session.Tick(0, first, 1, 1.002, first);
Check(singleMarketOpens == 1, "active symbol proceeds alone when peer is closed");
ExpectFault(() => session.Tick(1, first.AddSeconds(1), 2500, 2500.1, first.AddSeconds(1)),
    "F3M_TICK_OUTSIDE_DECLARED_SESSION");

Console.WriteLine("PASS native feed: quote pairing, prior-close ordering, OHLC, late tick, stall, session closure");

var growth = new BrokerGrowthShadow();
var btcStart = new DateTime(2026, 1, 4, 0, 0, 0, DateTimeKind.Utc);
const int warmup = 108 * 240;
for (int index = 0; index < warmup; index++)
{
    var at = btcStart.AddMinutes(index);
    var bid = 45000 + index * 0.01;
    growth.CloseBtc(new F3mSource15.Minute(at, bid, bid + 0.04, bid - 0.04, bid + 0.01, 0.10));
}
var impulseStart = btcStart.AddMinutes(warmup);
var before = growth.BtcCore;
for (int index = 0; index < 240; index++)
{
    var bid = 45300 + index * 4.0;
    growth.CloseBtc(new F3mSource15.Minute(impulseStart.AddMinutes(index), bid, bid + 4.1, bid - 0.1, bid + 4.0, 0.10));
    if (index < 239)
        Check(growth.BtcCore == before, "unclosed H4 impulse cannot produce a core mark");
}
Check(growth.BtcCore > before, "closed BTC impulse reaches the frozen growth generator");
growth.OpenEur(new(first, 1.2, 0.001));
growth.CloseFx(new(first, 1.2, 1.21, 1.19, 1.2, 0.001), new(first, 2500, 2501, 2499, 2500, 0.1));
Check(growth.BtcMinutes == warmup + 240 && growth.EurMinutes == 1 && growth.XauMinutes == 1,
    "each broker growth stream retains independent minute counts");
Console.WriteLine("PASS broker growth: BTC H4 trigger requires closure; EUR, XAU and BTC maintain independent input clocks");


static void Check(bool condition, string message)
{
    if (!condition)
        throw new InvalidOperationException(message);
}

static void ExpectFault(Action action, string message)
{
    try
    {
        action();
    }
    catch (InvalidOperationException error) when (error.Message == message)
    {
        return;
    }
    throw new InvalidOperationException($"Expected {message}");
}
