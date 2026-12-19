using Rizan.F3m;

if (args.Length != 2)
    throw new ArgumentException("Usage: PortfolioBridgeLoopback <loopback URL> <synthetic fixture token>");

using var client = new PortfolioBridgeClient(new Uri(args[0]), TimeSpan.FromSeconds(5), new LoopbackWire(), testLoopback: true);
var ready = await client.Connect("1234", args[1], Guid.NewGuid().ToString("N"), CancellationToken.None);
if (ready.GetProperty("revision").GetInt32() != 0 || ready.GetProperty("pending").ValueKind != System.Text.Json.JsonValueKind.Null)
    throw new InvalidOperationException("Loopback fixture requires fresh temporary state");

var revision = await client.Save(0, 1, new
{
    Schema = 1, AccountNumber = 1234, Revision = 1, ContractHash = PortfolioBridgeClient.FrozenNative,
    ExecutionModel = "F3M_NATIVE_WARM_RECOVERY_V1",
}, CancellationToken.None);
var key = "F3M-CROSS-TEST";
var intent = new OrderIntent(key, "XAUUSD", "BUY", 1, 100, 200, 100, 40, 10, 60, DateTime.UtcNow, revision);
if (!await client.Reserve(intent, CancellationToken.None) || await client.Reserve(intent, CancellationToken.None))
    throw new InvalidOperationException("Native client accepted a duplicate order reservation");

await client.Resolve(key, "POSITION_CONFIRMED", 1001, CancellationToken.None);
if (await client.Reserve(intent, CancellationToken.None))
    throw new InvalidOperationException("A resolved order identity was reused");

await client.Ping(CancellationToken.None);
Console.WriteLine("PASS .NET to Python WebSocket protocol: hello, fresh reserve, duplicate refusal, confirm, ping");

var router = new PortfolioOrderRouter(client);
var cancel = CancellationToken.None;
int brokerCalls = 0;
Task<long?> Confirm(OrderIntent reserved)
{
    brokerCalls++;
    if (reserved.Id != "F3M-ROUTER-FILL")
        throw new InvalidOperationException("Unexpected request reached the fake broker");
    return Task.FromResult<long?>(1002);
}

var fill = intent with { Id = "F3M-ROUTER-FILL", ObservedUtc = DateTime.UtcNow };
if (await router.Submit(fill, Confirm, cancel) != new PortfolioOrderResult(PortfolioOrderStatus.PositionConfirmed, 1002)
    || (await router.Submit(fill, Confirm, cancel)).Status != PortfolioOrderStatus.ReconciliationRequired
    || brokerCalls != 1)
    throw new InvalidOperationException("Router did not stop a repeated fill");

var skipped = intent with { Id = "F3M-ROUTER-SKIP", ObservedUtc = DateTime.UtcNow };
if ((await router.Submit(skipped, _ => Task.FromResult<long?>(null), cancel)).Status != PortfolioOrderStatus.NoSubmission
    || (await router.Submit(skipped, Confirm, cancel)).Status != PortfolioOrderStatus.ReconciliationRequired
    || brokerCalls != 1)
    throw new InvalidOperationException("Router did not journal a proved no-submission");

var unknown = intent with { Id = "F3M-ROUTER-UNKNOWN", ObservedUtc = DateTime.UtcNow };
async Task<long?> TimeoutAfterSubmission(OrderIntent _)
{
    brokerCalls++;
    await Task.Yield();
    throw new TimeoutException();
}

try
{
    await router.Submit(unknown, TimeoutAfterSubmission, cancel);
    throw new InvalidOperationException("Unknown broker status must stop execution");
}
catch (TimeoutException) { }

if ((await router.Submit(unknown, Confirm, cancel)).Status != PortfolioOrderStatus.ReconciliationRequired
    || brokerCalls != 2)
    throw new InvalidOperationException("An uncertain submit could reach the broker a second time");

var afterUnknown = intent with { Id = "F3M-ROUTER-AFTER-UNKNOWN", ObservedUtc = DateTime.UtcNow };
try
{
    await router.Submit(afterUnknown, Confirm, cancel);
    throw new InvalidOperationException("An uncertain submit must block other order IDs");
}
catch (PortfolioBridgeRejectedException error) when (error.Code == "PENDING_BROKER_RECONCILIATION" && brokerCalls == 2) { }

Console.WriteLine("PASS portfolio router: broker callback once, no-send journal, ambiguous submit blocks repeat and new intents");

await RecoveryFixture.Run(new Uri(args[0]), args[1], intent, cancel);
await JournalFixture.Run(new Uri(args[0]), args[1], cancel);

internal static class JournalFixture
{
    internal static async Task Run(Uri endpoint, string token, CancellationToken cancel)
    {
        int connections = 0;
        using var session = new PortfolioRecoveryConnection(_ => Task.FromResult(
            new PortfolioBridgeClient(endpoint, TimeSpan.FromSeconds(5),
                ++connections == 1 ? new LostJournalAck() : new LoopbackWire(), testLoopback: true)), "1236", token);
        await session.Reconnect(cancel);
        var journal = new DurableReplayJournal(session, "F3M_No_testbuild");
        await foreach (var _ in journal.Restore(cancel)) throw new Exception("Fixture journal not empty");
        var batch = new[] { ReplayRecord.Create("Header", new { Build = "testbuild", Order = "No" }),
                            ReplayRecord.Create("Ready", new { Birth = DateTime.UtcNow }) };
        await journal.Append(batch, cancel);
        if (connections != 2 || journal.Sequence != 2) throw new Exception("Lost ACK recovery failed");
        await journal.Append(new[] { ReplayRecord.Create("Event", new { Kind = "MARK", Balance = 100 }) }, cancel);
        var recovered = new DurableReplayJournal(session, "F3M_No_testbuild");
        var rows = new List<ReplayRecord>();
        await foreach (var row in recovered.Restore(cancel)) rows.Add(row);
        if (recovered.Sequence != 3 || string.Join(',', rows.Select(r => r.Kind)) != "Header,Ready,Event")
            throw new Exception("Restored engine input journal is incomplete or duplicated");
        await recovered.Append(new[] { ReplayRecord.Create("Claim", new { Request = "test-only" }) }, cancel);
        if (recovered.Sequence != 4) throw new Exception("Restored journal cannot append at durable cursor");
        Console.WriteLine("PASS durable replay journal: ACK loss, reconnect, exact replay, append after restore");
    }

    private sealed class LostJournalAck : IPortfolioWire
    {
        private readonly LoopbackWire socket = new();
        public Task Connect(Uri endpoint, CancellationToken cancel) => socket.Connect(endpoint, cancel);
        public async Task<string> RoundTrip(string payload, CancellationToken cancel)
        {
            var response = await socket.RoundTrip(payload, cancel);
            using var request = System.Text.Json.JsonDocument.Parse(payload);
            if (request.RootElement.GetProperty("type").GetString() == "journal_append")
            {
                socket.Dispose();
                throw new IOException("Simulated lost durable journal ACK");
            }
            return response;
        }
        public void Dispose() => socket.Dispose();
    }
}

internal static class RecoveryFixture
{
    internal static async Task Run(Uri endpoint, string token, OrderIntent template, CancellationToken cancel)
    {
        int connections = 0;
        using var session = new PortfolioRecoveryConnection(_ =>
        {
            connections++;
            IPortfolioWire transport = connections switch
            {
                1 => new CutConnection("reserve"),
                2 => new CutConnection("events"),
                3 => new CutConnection("ping"),
                _ => new LoopbackWire(),
            };
            return Task.FromResult(new PortfolioBridgeClient(endpoint, TimeSpan.FromSeconds(5), transport, testLoopback: true));
        }, "1235", token);

        await session.Reconnect(cancel);
        var revision = await session.Client.Save(0, 1, new
        {
            Schema = 1, AccountNumber = 1235, Revision = 1, ContractHash = PortfolioBridgeClient.FrozenNative,
            ExecutionModel = "F3M_NATIVE_WARM_RECOVERY_V1",
        }, cancel);
        var intent = template with { Id = "F3M-RECOVER-1", ObservedUtc = DateTime.UtcNow, CheckpointRevision = revision };
        int brokerCalls = 0;
        try
        {
            await new PortfolioOrderRouter(session.Client).Submit(intent, _ =>
            {
                brokerCalls++;
                return Task.FromResult<long?>(1003);
            }, cancel);
            throw new InvalidOperationException("Fixture must lose the committed reservation acknowledgement");
        }
        catch (IOException) { }

        var ready = await session.Reconnect(cancel);
        if (ready.GetProperty("revision").GetInt64() != 1 ||
            ready.GetProperty("pending").GetProperty("id").GetString() != intent.Id || brokerCalls != 0)
            throw new InvalidOperationException("Recovery lost the checkpoint, pending reservation or broker gate");
        var rows = await session.ReadEvents(0, 20, cancel);
        if (connections != 3 || rows.GetArrayLength() != 1 || rows[0].GetProperty("kind").GetString() != "RESERVED")
            throw new InvalidOperationException("Lost event-read response did not recover against the same cursor");

        await session.Heartbeat(cancel);
        if (connections != 4 || session.Ready.GetProperty("pending").GetProperty("id").GetString() != intent.Id)
            throw new InvalidOperationException("Heartbeat reconnect lost the pending order claim");

        var cutoff = rows[0].GetProperty("sequence").GetInt64();
        await session.Client.Resolve(intent.Id, "POSITION_CONFIRMED", 1003, cancel);
        var closeUtc = DateTime.UtcNow;
        await session.Client.RecordClose(intent.Id, 1003, closeUtc, cancel);
        await session.Client.RecordClose(intent.Id, 1003, closeUtc, cancel);
        var tail = await session.ReadEvents(cutoff, 20, cancel);
        if (tail.GetArrayLength() != 2 || tail[0].GetProperty("kind").GetString() != "POSITION_CONFIRMED" ||
            tail[1].GetProperty("kind").GetString() != "POSITION_CLOSED")
            throw new InvalidOperationException("The durable event tail is incomplete or duplicated");
        Console.WriteLine("PASS reconnect: checkpoint and claim recover, submit stays blocked, event cursor resumes, duplicate close suppressed");
    }

    // Deliberately discard a response after the Python server handled it.
    private sealed class CutConnection(string message) : IPortfolioWire
    {
        private readonly LoopbackWire _socket = new();

        public Task Connect(Uri endpoint, CancellationToken cancel) => _socket.Connect(endpoint, cancel);

        public async Task<string> RoundTrip(string payload, CancellationToken cancel)
        {
            var response = await _socket.RoundTrip(payload, cancel);
            using var request = System.Text.Json.JsonDocument.Parse(payload);
            if (request.RootElement.GetProperty("type").GetString() == message)
            {
                _socket.Dispose();
                throw new IOException("Simulated discarded acknowledgement");
            }
            return response;
        }

        public void Dispose() => _socket.Dispose();
    }
}
