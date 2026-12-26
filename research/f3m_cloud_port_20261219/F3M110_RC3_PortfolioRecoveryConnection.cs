using System.Net.WebSockets;
using System.Text.Json;

namespace Rizan.F3m;

internal sealed class PortfolioRecoveryConnection : IDisposable
{
    private readonly Func<CancellationToken, Task<PortfolioBridgeClient>> _createClient;
    private readonly string _account, _token;
    private readonly string _lease = Guid.NewGuid().ToString("N");
    private PortfolioBridgeClient? _client;

    // Called by a serialized coordinator. A recovered connection provides state
    // for reconciliation and must never replay a request that can call the broker.
    public PortfolioRecoveryConnection(Func<CancellationToken, Task<PortfolioBridgeClient>> createClient,
        string account, string token)
    {
        _createClient = createClient;
        _account = account;
        _token = token;
    }

    public PortfolioBridgeClient Client => _client is { Faulted: false } client ? client :
        throw new InvalidOperationException("Portfolio bridge has no recovered session");
    public JsonElement Ready { get; private set; }

    public async Task<JsonElement> Reconnect(CancellationToken cancel)
    {
        Dispose();
        using var recovery = CancellationTokenSource.CreateLinkedTokenSource(cancel);
        recovery.CancelAfter(TimeSpan.FromSeconds(60));
        for (int attempt = 0; ; attempt++)
        {
            var client = await _createClient(recovery.Token);
            try
            {
                var ready = await client.Connect(_account, _token, _lease, recovery.Token);
                _ = ready.GetProperty("state");
                _ = ready.GetProperty("pending");
                _ = ready.GetProperty("revision").GetInt64();
                Ready = ready;
                _client = client;
                return ready;
            }
            catch (Exception error)
            {
                client.Dispose();
                if (!Recoverable(error, recovery.Token))
                    throw;
                var delay = TimeSpan.FromMilliseconds(Math.Min(5000, 250 * (1 << Math.Min(attempt, 5))));
                await Task.Delay(delay, recovery.Token);
            }
        }
    }


    // Startup has no armed native engine and no broker actions. Recover from a
    // transient transport failure here without killing/recreating the cBot.
    // Runtime Reconnect retains its original bounded, fail-closed behaviour.
    internal async Task<JsonElement> ReconnectStartup(CancellationToken cancel,
        Action<int,string,string,bool> report, Func<TimeSpan,CancellationToken,Task>? wait=null)
    {
        Dispose();
        wait ??= (delay,ct)=>Task.Delay(delay,ct);
        void Report(int attempt,string stage,string reason,bool retry){try{report(attempt,stage,reason,retry);}catch{}}
        for(int attempt=1;;attempt=attempt==int.MaxValue?attempt:attempt+1)
        {
            cancel.ThrowIfCancellationRequested();
            Report(attempt,"transport","START",true);
            var client=await _createClient(cancel);
            try
            {
                var ready=await client.Connect(_account,_token,_lease,cancel);
                _=ready.GetProperty("state");_=ready.GetProperty("pending");_=ready.GetProperty("revision").GetInt64();
                Ready=ready;_client=client;Report(attempt,"ready","CONNECTED",false);return ready;
            }
            catch(Exception error)
            {
                var phase=client.ConnectStage;
                client.Dispose();
                if(cancel.IsCancellationRequested)throw new OperationCanceledException(cancel);
                bool retry=error is not InvalidDataException&&Recoverable(error,cancel);
                Report(attempt,phase,StartupReason(error),retry);
                if(!retry)throw;
                int seconds=Math.Min(60,2<<Math.Min(attempt-1,5));
                await wait(TimeSpan.FromSeconds(seconds),cancel);
            }
        }
    }
    private static string StartupReason(Exception e)=>e switch
    {
        PortfolioBridgeRejectedException {Code:"AUTH_FAILED"} => "AUTH_FAILED",
        PortfolioBridgeRejectedException {Code:"LEASE_BUSY"} => "LEASE_BUSY",
        PortfolioBridgeRejectedException {Code:"LEASE_EXPIRED"} => "LEASE_EXPIRED",
        PortfolioBridgeRejectedException {Code:"F3M_ACCOUNT_OR_LEASE_INVALID"} => "ACCOUNT_OR_LEASE_INVALID",
        PortfolioBridgeRejectedException {Code:"F3M_CONTRACT_OR_PATH_INVALID"} => "CONTRACT_OR_PATH_INVALID",
        PortfolioBridgeRejectedException => "BRIDGE_REJECTED",
        OperationCanceledException => "TIMEOUT",
        WebSocketException => "WEBSOCKET_ERROR",
        InvalidDataException => "RESPONSE_INVALID",
        IOException => "TRANSPORT_IO_ERROR",
        ArgumentException => "ENDPOINT_INVALID",
        _ => "STARTUP_ERROR"
    };

    public Task<JsonElement> ReadEvents(long after, int limit, CancellationToken cancel) =>
        Read(client => client.ReadEvents(after, limit, cancel), cancel);

    public Task<JsonElement> GetSnapshot(CancellationToken cancel)=>Read(client=>client.GetSnapshot(cancel),cancel);
    public Task<JsonElement> HistoryAdmission(long start,long end,CancellationToken cancel)=>Read(client=>client.HistoryAdmission(start,end,cancel),cancel);
    public Task<JsonElement> PriceManifest(CancellationToken cancel)=>Read(client=>client.PriceManifest(cancel),cancel);
    public Task<JsonElement> PricePage(string symbol,long start,long end,string dataset,CancellationToken cancel)=>Read(client=>client.PricePage(symbol,start,end,dataset,cancel),cancel);
    public Task<JsonElement> Heartbeat(CancellationToken cancel) =>
        Read(client => client.Ping(cancel), cancel);

    private async Task<JsonElement> Read(Func<PortfolioBridgeClient, Task<JsonElement>> read, CancellationToken cancel)
    {
        for (int retry = 0; ; retry++)
        {
            if (_client is null || _client.Faulted)
                await Reconnect(cancel);
            try { return await read(Client); }
            catch (Exception error)
            {
                Dispose();
                if (retry != 0 || !Recoverable(error, cancel))
                    throw;
            }
        }
    }

    private static bool Recoverable(Exception error, CancellationToken cancel) =>
        !cancel.IsCancellationRequested &&
        (error is IOException or WebSocketException or OperationCanceledException ||
            error is PortfolioBridgeRejectedException { Code: "LEASE_BUSY" or "LEASE_EXPIRED" });

    public void Dispose()
    {
        _client?.Dispose();
        _client = null;
        Ready = default;
    }
}

