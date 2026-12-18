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
