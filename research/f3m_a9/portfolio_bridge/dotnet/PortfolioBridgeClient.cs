using System.Text.Json;

namespace Rizan.F3m;

internal sealed record OrderIntent(string Id, string Symbol, string Side, double Units, double StopPips,
    double TargetPips, double Equity, double UsedMargin, double RequiredMargin, double FreeMargin,
    DateTime ObservedUtc, long CheckpointRevision)
{
    public object ToWire()
    {
        if (ObservedUtc.Kind != DateTimeKind.Utc)
            throw new ArgumentException("The order observation must be UTC");
        return new
        {
            id = Id, symbol = Symbol, side = Side, units = Units, stop_pips = StopPips,
            target_pips = TargetPips, equity = Equity, used_margin = UsedMargin,
            required_margin = RequiredMargin, free_margin = FreeMargin, observed_utc = ObservedUtc,
            checkpoint_revision = CheckpointRevision,
        };
    }
}

internal interface IPortfolioWire : IDisposable
{
    Task Connect(Uri endpoint, CancellationToken cancel);
    Task<string> RoundTrip(string payload, CancellationToken cancel);
}

internal sealed class PortfolioBridgeRejectedException(string code) : InvalidOperationException(code)
{
    public string Code { get; } = code;
}

internal sealed class PortfolioBridgeClient : IDisposable
{
    internal const string FrozenNative = "f2878471425b6371b384c1f88ba43677a5a83a83";
    private readonly IPortfolioWire _wire;
    private readonly SemaphoreSlim _request = new(1);
    private readonly TimeSpan _timeout;
    private readonly Uri _endpoint;
    internal bool Faulted { get; private set; }

    public PortfolioBridgeClient(Uri endpoint, TimeSpan timeout, IPortfolioWire wire, bool testLoopback = false)
    {
        bool transport = endpoint.Scheme == "wss" || (testLoopback && endpoint.IsLoopback && endpoint.Scheme == "ws");
        if (!transport || endpoint.AbsolutePath != "/f3m/portfolio" || endpoint.UserInfo.Length != 0
            || endpoint.Query.Length != 0 || endpoint.Fragment.Length != 0)
            throw new ArgumentException("Invalid portfolio bridge endpoint", nameof(endpoint));
        if (timeout <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(timeout));
        _wire = wire;
        _endpoint = endpoint;
        _timeout = timeout;
    }

    public async Task<JsonElement> Connect(string account, string token, string lease, CancellationToken cancel)
    {
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancel);
        timeout.CancelAfter(_timeout);
        await _wire.Connect(_endpoint, timeout.Token);
        return await Exchange(new { type = "hello", account, token, lease, contract = FrozenNative }, "ready", cancel);
    }

    public Task<JsonElement> GetSnapshot(CancellationToken cancel)=>Exchange(new{type="snapshot_get"},"snapshot",cancel);
    public Task<JsonElement> HistoryAdmission(long start,long end,CancellationToken cancel)=>Exchange(new{type="history_admission",start,end},"history_admission",cancel);
    public Task<JsonElement> PriceManifest(CancellationToken cancel)=>Exchange(new{type="price_manifest"},"price_manifest",cancel);
    public Task<JsonElement> PricePage(string symbol,long start,long end,string dataset,CancellationToken cancel)=>Exchange(new{type="price_page",symbol,start,end,dataset},"price_page",cancel);
    public Task<JsonElement> Ping(CancellationToken cancel) => Exchange(new { type = "ping" }, "pong", cancel);

    public async Task<long> AppendJournal(string stream, long after, IReadOnlyList<ReplayRecord> records, CancellationToken cancel)
    {
        var reply = await Exchange(new { type = "journal_append", stream, after, records }, "journal_ack", cancel);
        long end = checked(after + records.Count);
        if (reply.GetProperty("stream").GetString() != stream || reply.GetProperty("after").GetInt64() != after
            || reply.GetProperty("committed_through").GetInt64() != end || reply.GetProperty("head").GetInt64() < end)
            throw new InvalidDataException("Replay journal acknowledgment mismatch");
        return end;
    }

    public async Task<JsonElement> ReadJournal(string stream, long after, int limit, CancellationToken cancel)
    {
        var reply = await Exchange(new { type = "journal_read", stream, after, limit }, "journal_page", cancel);
        if (reply.GetProperty("stream").GetString() != stream || reply.GetProperty("after").GetInt64() != after)
            throw new InvalidDataException("Replay journal identity mismatch");
        long head = reply.GetProperty("head").GetInt64(), expected = after;
        var records = reply.GetProperty("records");
        if (head < after || records.GetArrayLength() > limit)
            throw new InvalidDataException("Replay journal page outside requested range");
        foreach (var row in records.EnumerateArray())
        {
            if (row.GetProperty("sequence").GetInt64() != ++expected || expected > head)
                throw new InvalidDataException("Replay journal sequence gap");
            _ = row.GetProperty("record").Deserialize<ReplayRecord>() ??
                throw new InvalidDataException("Replay journal record missing");
        }
        if (expected == after && after < head)
            throw new InvalidDataException("Replay journal page prematurely empty");
        return reply;
    }

    public async Task<long> Save(long @base, long revision, object state, CancellationToken cancel)
    {
        var reply = await Exchange(new { type = "save", base_revision = @base, client_revision = revision, state }, "ack", cancel);
        if (reply.GetProperty("client_revision").GetInt64() != revision)
            throw new InvalidDataException("Checkpoint acknowledgment identity mismatch");
        return reply.GetProperty("revision").GetInt64();
    }

    public async Task<bool> Reserve(OrderIntent intent, CancellationToken cancel)
    {
        var reply = await Exchange(new { type = "reserve", intent = intent.ToWire() }, "reservation", cancel);
        if (reply.GetProperty("id").GetString() != intent.Id)
            throw new InvalidDataException("Order reservation identity mismatch");
        return reply.GetProperty("status").GetString() switch
        {
            "RESERVED" => true,
            "RECONCILE" => false,
            _ => throw new InvalidDataException("Unknown reservation status"),
        };
    }

    public async Task Resolve(string id, string status, long? positionId, CancellationToken cancel)
    {
        var reply = await Exchange(new { type = "resolve", id, status, position_id = positionId }, "resolved", cancel);
        if (reply.GetProperty("id").GetString() != id)
            throw new InvalidDataException("Broker resolution identity mismatch");
    }

    public async Task RecordClose(string id, long positionId, DateTime observed, CancellationToken cancel)
    {
        if (observed.Kind != DateTimeKind.Utc)
            throw new ArgumentException("Broker close observation must be UTC", nameof(observed));
        var reply = await Exchange(new
        {
            type = "record_close", id, position_id = positionId, observed_utc = observed,
        }, "close_recorded", cancel);
        if (reply.GetProperty("id").GetString() != id || reply.GetProperty("position_id").GetInt64() != positionId)
            throw new InvalidDataException("Broker close acknowledgment identity mismatch");
    }

    public async Task<JsonElement> ReadEvents(long after, int limit, CancellationToken cancel)
    {
        var reply = await Exchange(new { type = "events", after, limit }, "events", cancel);
        if (reply.GetProperty("after").GetInt64() != after)
            throw new InvalidDataException("Portfolio event cursor mismatch");
        var events = reply.GetProperty("events");
        long last = after;
        foreach (var item in events.EnumerateArray())
        {
            var sequence = item.GetProperty("sequence").GetInt64();
            if (sequence <= last)
                throw new InvalidDataException("Portfolio events were returned out of order");
            last = sequence;
        }
        return events;
    }

    private async Task<JsonElement> Exchange(object request, string expected, CancellationToken cancel)
    {
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancel);
        timeout.CancelAfter(_timeout);
        await _request.WaitAsync(timeout.Token);
        try
        {
            string reply = await _wire.RoundTrip(JsonSerializer.Serialize(request), timeout.Token);
            using var document = JsonDocument.Parse(reply);
            var type = document.RootElement.GetProperty("type").GetString();
            if (type == "error")
                throw new PortfolioBridgeRejectedException(document.RootElement.GetProperty("code").GetString() ?? "UNKNOWN");
            if (type != expected)
                throw new InvalidDataException("Portfolio bridge did not grant the requested action");
            return document.RootElement.Clone();
        }
        catch
        {
            // A timeout or malformed reply never authorizes an order retry.
            Faulted = true;
            _wire.Dispose();
            throw;
        }
        finally
        {
            _request.Release();
        }
    }

    public void Dispose()
    {
        _wire.Dispose();
        _request.Dispose();
    }
}
