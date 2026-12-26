using System;
using cAlgo.API;

namespace Rizan.Diagnostics
{
    [Robot(TimeZone = TimeZones.UTC, AccessRights = AccessRights.None)]
    public class F3MCloudLinkProbe : Robot
    {
        [Parameter("Bridge WSS", DefaultValue = "wss://rizan-bridge.duckdns.org:25345/f3m/portfolio")]
        public string Endpoint { get; set; }
        private WebSocketClient client;
        private int phase;
        private int seconds;
        private bool open;
        private bool closing;
        protected override void OnStart()
        {
            if (!Uri.TryCreate(Endpoint, UriKind.Absolute, out var uri) ||
                uri.Scheme != "wss" || uri.Port != 25345 ||
                !string.IsNullOrEmpty(uri.UserInfo) || !string.IsNullOrEmpty(uri.Query))
            { Print("F3M_PROBE INVALID_ENDPOINT"); Stop(); return; }
            Print("F3M_PROBE START no_auth no_trading default_sdk_then_options");
            Timer.Start(1);
            TryConnect();
        }
        private void TryConnect()
        {
            seconds=0;open=false;
            try
            {
                closing=false;
                client=phase==0 ? new WebSocketClient() :
                    new WebSocketClient(new WebSocketClientOptions { Timeout=TimeSpan.FromSeconds(12) });
                var current=client;
                client.Connected+=_=>BeginInvokeOnMainThread(()=>
                {
                    if (ReferenceEquals(client,current)&&!closing)
                    { open=true; Print("F3M_PROBE CONNECTED mode={0}",phase==0?"default":"timeout_options"); }
                });
                client.Disconnected+=_=>BeginInvokeOnMainThread(()=>
                {
                    if (ReferenceEquals(client,current)&&!closing)
                        Print("F3M_PROBE DISCONNECTED mode={0}",phase==0?"default":"timeout_options");
                });
                Print("F3M_PROBE TRY mode={0}",phase==0?"default":"timeout_options");
                client.Connect(new Uri(Endpoint));
                Print("F3M_PROBE RETURN state={0}",client.State);
            }
            catch (Exception e) { Print("F3M_PROBE EXCEPTION type={0}",e.GetType().Name); }
        }
        private void DisposeSocket()
        { closing=true; var c=client;client=null;try{c?.Dispose();}catch{} }
        protected override void OnTimer()
        {
            seconds++;
            if (client!=null && client.State==WebSocketClientState.Open) open=true;
            if (!open && seconds < (phase==0?40:25)) return;
            Print("F3M_PROBE RESULT mode={0} connected={1} elapsed_seconds={2}",
                phase==0?"default":"timeout_options",open,seconds);
            DisposeSocket();
            if(phase==0){phase=1;TryConnect();return;}
            Print("F3M_PROBE COMPLETE no_auth no_trading");
            Timer.Stop();Stop();
        }
        protected override void OnStop(){Timer.Stop();DisposeSocket();}
    }
}
