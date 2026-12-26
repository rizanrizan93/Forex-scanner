using Rizan.F3m;
using System.Text.Json;

internal static class F3M110RC3StartupConnectionFixture
{
    static void Check(bool ok,string label){if(!ok)throw new InvalidOperationException(label);Console.WriteLine("PASS "+label);}
    static Task NoDelay(TimeSpan d,CancellationToken cancel){cancel.ThrowIfCancellationRequested();return Task.CompletedTask;}
    sealed class ScriptedWire : IPortfolioWire
    {
        readonly string outcome;
        readonly List<string> leases;
        internal ScriptedWire(string outcome,List<string> leases){this.outcome=outcome;this.leases=leases;}
        public Task Connect(Uri endpoint,CancellationToken cancel)
        {
            cancel.ThrowIfCancellationRequested();
            if(outcome=="transport")throw new IOException("synthetic transport failure");
            return Task.CompletedTask;
        }
        public Task<string> RoundTrip(string payload,CancellationToken cancel)
        {
            cancel.ThrowIfCancellationRequested();
            using var j=JsonDocument.Parse(payload);
            Check(j.RootElement.GetProperty("type").GetString()=="hello","startup-sends-only-hello");
            leases.Add(j.RootElement.GetProperty("lease").GetString()!);
            return outcome switch
            {
                "hello_timeout"=>Task.FromException<string>(new OperationCanceledException("synthetic attempt timeout")),
                "busy"=>Task.FromResult("{\"type\":\"error\",\"code\":\"LEASE_BUSY\"}"),
                "auth"=>Task.FromResult("{\"type\":\"error\",\"code\":\"AUTH_FAILED\"}"),
                "invalid"=>Task.FromResult("{\"type\":\"ready\",\"revision\":0}"),
                _=>Task.FromResult("{\"type\":\"ready\",\"revision\":0,\"state\":null,\"pending\":[]}")
            };
        }
        public void Dispose(){}
    }
    static PortfolioBridgeClient Client(string mode,List<string> leases)=>new(new Uri("ws://127.0.0.1/f3m/portfolio"),TimeSpan.FromSeconds(1),new ScriptedWire(mode,leases),testLoopback:true);
    internal static void Run()=>RunAsync().GetAwaiter().GetResult();
    static async Task RunAsync()
    {
        var events=new List<(int attempt,string phase,string reason,bool retry)>();var leases=new List<string>();
        var script=new Queue<string>(new[]{"transport","hello_timeout","busy","success"});
        using(var s=new PortfolioRecoveryConnection(_=>Task.FromResult(Client(script.Dequeue(),leases)),"fixture","fixture-no-real-token"))
        {
            await s.ReconnectStartup(CancellationToken.None,(a,p,r,t)=>events.Add((a,p,r,t)),NoDelay);
            Check(events.Any(x=>x.phase=="transport"&&x.reason=="TRANSPORT_IO_ERROR"&&x.retry),"startup-transport-failure-retry");
            Check(events.Any(x=>x.phase=="hello"&&x.reason=="TIMEOUT"&&x.retry),"startup-hello-timeout-retry");
            Check(events.Any(x=>x.reason=="LEASE_BUSY"&&x.retry),"startup-lease-busy-retry");
            Check(events.Last()==(4,"ready","CONNECTED",false)&&script.Count==0,"startup-self-recovers-no-restart");
            Check(leases.Count==3&&leases.Distinct().Count()==1,"startup-stable-lease-identity");
        }
        int attempts=0;events.Clear();
        using(var s=new PortfolioRecoveryConnection(_=>{attempts++;return Task.FromResult(Client("auth",leases));},"fixture","fixture-no-real-token"))
        {
            bool caught=false;try{await s.ReconnectStartup(CancellationToken.None,(a,p,r,t)=>events.Add((a,p,r,t)),NoDelay);}catch(PortfolioBridgeRejectedException ex){caught=ex.Code=="AUTH_FAILED";}
            Check(caught&&attempts==1&&events.Last()==(1,"hello","AUTH_FAILED",false),"startup-auth-fail-closed");
        }
        attempts=0;events.Clear();
        using(var s=new PortfolioRecoveryConnection(_=>{attempts++;return Task.FromResult(Client("invalid",leases));},"fixture","fixture-no-real-token"))
        {
            bool caught=false;try{await s.ReconnectStartup(CancellationToken.None,(a,p,r,t)=>events.Add((a,p,r,t)),NoDelay);}catch(KeyNotFoundException){caught=true;}
            Check(caught&&attempts==1&&!events.Last().retry,"startup-malformed-ready-fail-closed");
        }
        attempts=0;using var cancel=new CancellationTokenSource();
        using(var s=new PortfolioRecoveryConnection(_=>{attempts++;return Task.FromResult(Client("transport",leases));},"fixture","fixture-no-real-token"))
        {
            bool stopped=false;try{await s.ReconnectStartup(cancel.Token,(_,_,_,_)=>{},(delay,ct)=>{Check(delay==TimeSpan.FromSeconds(2),"startup-bounded-backoff");cancel.Cancel();return Task.FromCanceled(ct);});}catch(OperationCanceledException){stopped=true;}
            Check(stopped&&attempts==1,"startup-stop-cancels-retry");
        }
        Console.WriteLine("F3M110_RC3_STARTUP_CONNECTION_FIXTURES_PASS broker_orders=0 sdk_cloud_transport_verified=false");
    }
}
