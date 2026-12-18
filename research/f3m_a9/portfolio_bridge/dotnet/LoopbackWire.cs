using System.Net.WebSockets;
using System.Text;

namespace Rizan.F3m;

// Transport fixture. The cTrader Algo package links only the protocol client.
internal sealed class LoopbackWire : IPortfolioWire
{
    private readonly ClientWebSocket _socket = new();

    public Task Connect(Uri endpoint, CancellationToken cancel) => _socket.ConnectAsync(endpoint, cancel);

    public async Task<string> RoundTrip(string payload, CancellationToken cancel)
    {
        await _socket.SendAsync(new ArraySegment<byte>(Encoding.UTF8.GetBytes(payload)),
            WebSocketMessageType.Text, true, cancel);
        var chunk = new byte[8192];
        using var body = new MemoryStream();
        WebSocketReceiveResult part;
        do
        {
            part = await _socket.ReceiveAsync(new ArraySegment<byte>(chunk), cancel);
            if (part.MessageType != WebSocketMessageType.Text || body.Length + part.Count > 1024 * 1024)
                throw new InvalidDataException("Invalid portfolio bridge frame");
            body.Write(chunk, 0, part.Count);
        } while (!part.EndOfMessage);
        return Encoding.UTF8.GetString(body.ToArray());
    }

    public void Dispose() => _socket.Dispose();
}
