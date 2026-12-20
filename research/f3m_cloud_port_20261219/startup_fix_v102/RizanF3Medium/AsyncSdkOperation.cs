namespace Rizan.CTrader;
// Called only by the native worker. The SDK request starts on the main thread
// and returns immediately; heartbeats continue while its callback is pending.
internal static class AsyncSdkOperation
{
    internal static T Wait<T>(Action<Action> dispatch,Action<Action<T>> begin,
        CancellationToken cancel,Action pulse,TimeSpan? interval=null)
    {
        cancel.ThrowIfCancellationRequested();
        var completion=new TaskCompletionSource<T>(TaskCreationOptions.RunContinuationsAsynchronously);
        using var registration=cancel.Register(()=>completion.TrySetCanceled(cancel));
        dispatch(()=>{
            if(cancel.IsCancellationRequested)return;
            try{begin(value=>completion.TrySetResult(value));}
            catch(Exception error){completion.TrySetException(error);}
        });
        while(true){
            cancel.ThrowIfCancellationRequested();
            try{return completion.Task.WaitAsync(interval??TimeSpan.FromSeconds(2),cancel).GetAwaiter().GetResult();}
            catch(TimeoutException){pulse();}
        }
    }
}
