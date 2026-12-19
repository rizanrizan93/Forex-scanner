using System.Runtime.CompilerServices;
using System.Text.Json;

namespace Rizan.F3m;

internal sealed record ReplayRecord(string Kind, JsonElement Data)
{
    public static ReplayRecord Create<T>(string kind, T data) => new(kind, JsonSerializer.SerializeToElement(data));
}

// Used by one serialized engine actor. Network waits are asynchronous and must
// never block the cTrader main thread. No broker callback is held by this class.
internal sealed class DurableReplayJournal
{
    private readonly PortfolioRecoveryConnection session;
    private readonly string stream;
    private bool opened, replayComplete, busy;
    public long Sequence { get; private set; }

    public DurableReplayJournal(PortfolioRecoveryConnection session, string stream)
    {
        this.session = session;
        this.stream = stream;
    }

    public async IAsyncEnumerable<ReplayRecord> Restore([EnumeratorCancellation] CancellationToken cancel)
    {
        if (opened || busy) throw new InvalidOperationException("JOURNAL_ALREADY_OPENED");
        opened = busy = true;
        try
        {
            long? expectedHead = null;
            do
            {
                var page = await RetryRead(Sequence, cancel);
                long head = page.GetProperty("head").GetInt64();
                expectedHead ??= head;
                if (head != expectedHead)
                    throw new InvalidDataException("Replay journal changed during recovery");
                foreach (var row in page.GetProperty("records").EnumerateArray())
                {
                    cancel.ThrowIfCancellationRequested();
                    yield return row.GetProperty("record").Deserialize<ReplayRecord>()!;
                    Sequence = row.GetProperty("sequence").GetInt64();
                }
            } while (Sequence < expectedHead);
            replayComplete = true;
        }
        finally { busy = false; }
    }

    private async Task<JsonElement> RetryRead(long after, CancellationToken cancel)
    {
        for (int retry = 0; ; retry++)
        {
            try { return await session.Client.ReadJournal(stream, after, 128, cancel); }
            catch (Exception error) when (retry == 0 && Recoverable(error, cancel))
            { await session.Reconnect(cancel); }
        }
    }

    public async Task Append(IReadOnlyList<ReplayRecord> records, CancellationToken cancel)
    {
        if (!replayComplete || busy) throw new InvalidOperationException("JOURNAL_NOT_READY");
        if (records.Count is < 1 or > 128) throw new ArgumentException("JOURNAL_BATCH_INVALID");
        // Copy before awaiting so callers cannot mutate the payload of a retry.
        var frozen = records.Select(r => new ReplayRecord(r.Kind, r.Data.Clone())).ToArray();
        busy = true;
        try
        {
            for (int retry = 0; ; retry++)
            {
                try
                {
                    Sequence = await session.Client.AppendJournal(stream, Sequence, frozen, cancel);
                    return;
                }
                catch (Exception error) when (retry == 0 && Recoverable(error, cancel))
                { await session.Reconnect(cancel); }
            }
        }
        catch
        {
            // Do not accept a different next batch after an uncertain append.
            replayComplete = false;
            throw;
        }
        finally { busy = false; }
    }

    private static bool Recoverable(Exception error, CancellationToken cancel) =>
        !cancel.IsCancellationRequested && (error is IOException or System.Net.WebSockets.WebSocketException
            or OperationCanceledException);
}
