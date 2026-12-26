using cAlgo.API;
using Rizan.F3m;

namespace Rizan.CTrader;

// Cloud supports the SDK WebSocket API on port 25345. No alternate transport,
// certificate bypass, credentials in diagnostics, or fabricated bridge replies.
internal sealed class CloudPortfolioWire : IPortfolioWire
{
    private readonly Action<Action> dispatch;
    private readonly Action<string>? diagnostic;
    private WebSocketClient? socket;
    private TaskCompletionSource<bool>? connecting;
    private TaskCompletionSource<string>? pending;
    private bool connected,helloSent;
    private int disposed;

    internal CloudPortfolioWire(Action<Action> dispatch,Action<string>? diagnostic=null)
    {this.dispatch=dispatch;this.diagnostic=diagnostic;}
    private void Note(string phase){try{diagnostic?.Invoke(phase);}catch{}}
    private bool Current(WebSocketClient current)=>ReferenceEquals(current,socket)&&Volatile.Read(ref disposed)==0;

    // Runs only on the cTrader dispatcher. Ready may be signalled by the SDK
    // callback OR by its authoritative Open state if the callback is delayed.
    private void FinishConnect(WebSocketClient current,string source)
    {
        if(!Current(current)||connected||current.State!=WebSocketClientState.Open)return;
        connected=true;
        var ready=connecting;connecting=null;
        Note("phase=transport_open source="+source);
        ready?.TrySetResult(true);
    }
    private void Observe(WebSocketClient current)
    {
        if(!Current(current))return;
        if(current.State==WebSocketClientState.Open)FinishConnect(current,"sdk_state");
        else if(current.State is WebSocketClientState.Closed or WebSocketClientState.Aborted)
        {Note("phase=transport_closed state="+current.State);Fail(new IOException("PORTFOLIO_WSS_CLOSED_DURING_CONNECT"));}
    }
    public async Task Connect(Uri endpoint,CancellationToken cancel)
    {
        cancel.ThrowIfCancellationRequested();
        if(endpoint.Scheme!="wss"||endpoint.Port!=25345)throw new ArgumentException("CTRADER_CLOUD_REQUIRES_WSS_PORT_25345");
        var ready=new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        dispatch(()=>
        {
            if(cancel.IsCancellationRequested){ready.TrySetCanceled(cancel);return;}
            if(Volatile.Read(ref disposed)!=0){ready.TrySetException(new ObjectDisposedException(nameof(CloudPortfolioWire)));return;}
            if(socket!=null){ready.TrySetException(new InvalidOperationException("WIRE_ALREADY_CONNECTED"));return;}
            connecting=ready;
            try
            {
                Note("phase=transport_connect_begin");
                socket=new WebSocketClient(new WebSocketClientOptions{Timeout=TimeSpan.FromSeconds(12)});
                var current=socket;
                current.Connected+=_=>dispatch(()=>
                {
                    if(Current(current))try{FinishConnect(current,"sdk_event");}catch(Exception e){Fail(e);}
                });
                current.TextReceived+=message=>dispatch(()=>
                {
                    if(!Current(current))return;
                    var reply=pending;pending=null;
                    if(reply==null){Fail(new IOException("UNSOLICITED_PORTFOLIO_REPLY"));return;}
                    if(System.Text.Encoding.UTF8.GetByteCount(message.Text)>1024*1024)
                    {reply.TrySetException(new IOException("PORTFOLIO_REPLY_TOO_LARGE"));Dispose();return;}
                    reply.TrySetResult(message.Text);
                });
                current.Disconnected+=_=>dispatch(()=>
                {
                    if(Current(current)){Note("phase=transport_disconnected");Fail(new IOException("PORTFOLIO_WSS_DISCONNECTED"));}
                });
                current.Connect(endpoint);
                if(Current(current)){Note("phase=transport_connect_return state="+current.State);Observe(current);}
            }
            catch(Exception error){Note("phase=transport_connect_exception type="+error.GetType().Name);Fail(error);}
        });
        try
        {
            while(!ready.Task.IsCompleted)
            {
                if(await Task.WhenAny(ready.Task,Task.Delay(1000,cancel)).ConfigureAwait(false)==ready.Task)break;
                cancel.ThrowIfCancellationRequested();
                // Only one state check may be queued; it cannot accumulate
                // if the platform dispatcher stalls or the user stops.
                var checkedState=new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
                dispatch(()=>
                {
                    try{if(!cancel.IsCancellationRequested&&socket is {} current)Observe(current);}
                    catch(Exception e){Fail(e);}
                    finally{checkedState.TrySetResult(true);}
                });
                await Task.WhenAny(ready.Task,checkedState.Task).WaitAsync(cancel).ConfigureAwait(false);
            }
            await ready.Task.WaitAsync(cancel).ConfigureAwait(false);
        }
        catch{Dispose();throw;}
    }
    public async Task<string> RoundTrip(string payload,CancellationToken cancel)
    {
        cancel.ThrowIfCancellationRequested();
        var reply=new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
        dispatch(()=>
        {
            if(cancel.IsCancellationRequested){reply.TrySetCanceled(cancel);return;}
            if(Volatile.Read(ref disposed)!=0||!connected||socket==null)
            {reply.TrySetException(new IOException("PORTFOLIO_WSS_NOT_CONNECTED"));return;}
            if(pending!=null){reply.TrySetException(new InvalidOperationException("PORTFOLIO_REQUEST_IN_FLIGHT"));return;}
            pending=reply;
            try
            {
                if(!helloSent){helloSent=true;Note("phase=hello_send");}
                socket.Send(payload);
            }
            catch(Exception e){Fail(e);}
        });
        try{return await reply.Task.WaitAsync(cancel).ConfigureAwait(false);}
        catch{Dispose();throw;}
    }
    private void Fail(Exception e)
    {
        connected=false;
        connecting?.TrySetException(e);connecting=null;
        pending?.TrySetException(e);pending=null;
        Dispose();
    }
    public void Dispose()
    {
        if(Interlocked.Exchange(ref disposed,1)!=0)return;
        dispatch(()=>
        {
            connected=false;
            connecting?.TrySetCanceled();connecting=null;
            pending?.TrySetCanceled();pending=null;
            var current=socket;socket=null;
            try{current?.Dispose();}catch{Note("phase=transport_dispose_error");}
        });
    }
}
