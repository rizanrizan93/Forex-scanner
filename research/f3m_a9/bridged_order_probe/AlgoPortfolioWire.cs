using System.Text;
using cAlgo.API;
using Rizan.F3m;

namespace Rizan.Research;

internal sealed class AlgoPortfolioWire : IPortfolioWire
{
    private readonly WebSocketClient _socket = new();
    private readonly Func<Action, Task> _dispatch;
    private readonly TaskCompletionSource<bool> _connected = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private TaskCompletionSource<string>? _pending;
    private int _disposed;

    public AlgoPortfolioWire(Func<Action, Task> dispatch)
    {
        _dispatch = dispatch;
        _socket.Connected += _ => _connected.TrySetResult(true);
        _socket.Disconnected += message => Fail(message.Client.CloseStatusDescription == "F3M_PORTFOLIO_DISABLED"
            ? new PortfolioBridgeRejectedException("F3M_PORTFOLIO_DISABLED")
            : new IOException("cTrader portfolio bridge disconnected"));
        _socket.TextReceived += message =>
        {
            var pending = Volatile.Read(ref _pending);
            if (Encoding.UTF8.GetByteCount(message.Text) > 1024 * 1024)
                pending?.TrySetException(new InvalidDataException("Portfolio frame exceeds the server limit"));
            else
                pending?.TrySetResult(message.Text);
        };
    }

    public async Task Connect(Uri endpoint, CancellationToken cancel)
    {
        await _dispatch(() => _socket.Connect(endpoint)).WaitAsync(cancel);
        await _connected.Task.WaitAsync(cancel);
    }

    public async Task<string> RoundTrip(string payload, CancellationToken cancel)
    {
        var response = new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
        if (Interlocked.CompareExchange(ref _pending, response, null) != null)
            throw new InvalidOperationException("Portfolio request already in flight");
        try
        {
            await _dispatch(() =>
            {
                cancel.ThrowIfCancellationRequested();
                _socket.Send(payload);
            }).WaitAsync(cancel);
            return await response.Task.WaitAsync(cancel);
        }
        finally
        {
            Interlocked.CompareExchange(ref _pending, null, response);
        }
    }

    private void Fail(Exception error)
    {
        _connected.TrySetException(error);
        Volatile.Read(ref _pending)?.TrySetException(error);
    }

    public void Dispose()
    {
        if (Interlocked.Exchange(ref _disposed, 1) == 0)
            _ = _dispatch(_socket.Dispose);
    }
}
