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
catch (InvalidDataException) when (brokerCalls == 2) { }

Console.WriteLine("PASS portfolio router: broker callback once, no-send journal, ambiguous submit blocks repeat and new intents");
