using System.Text.Json;
using System.Diagnostics;
using Rizan.F3m;

// Synthetic isolated test only. No production inputs or broker calls.
internal static class BulkRecoveryFixture
{
    internal static async Task Run(Uri endpoint, string fixtureCredential, CancellationToken cancel)
    {
        bool legacy = Environment.GetEnvironmentVariable("F3M_EXPECT_LEGACY") == "1";
        var state = new ReadState();
        int connections = 0;
        using var session = new PortfolioRecoveryConnection(_ =>
        {
            connections++;
            return Task.FromResult(new PortfolioBridgeClient(endpoint, TimeSpan.FromSeconds(5),
                new DropReadReply(state), testLoopback: true));
        }, "1237", fixtureCredential);
        await session.Reconnect(cancel);
        const string stream = "F3M_BULK_RECOVERY_FIXTURE";
        var writer = new DurableReplayJournal(session, stream);
        await foreach (var _ in writer.Restore(cancel)) throw new Exception("Fixture not empty");

        // Two large bootstrap records exercise the wire byte cap, followed by
        // sufficiently many event records for multi-page and legacy reads.
        int count = int.TryParse(Environment.GetEnvironmentVariable("F3M_FIXTURE_COUNT"), out int requested) ? requested : 1500;
        if (count is < 1500 or > 1000000) throw new ArgumentOutOfRangeException(nameof(count));
        var seedClock = Stopwatch.StartNew();
        string Payload(int index) => index < 2 ? new string((char)('A' + index), 240000)
            : new string((char)('a' + index % 26), 100);
        for (int start = 0; start < count; start += 128)
        {
            var batch = Enumerable.Range(start, Math.Min(128, count - start))
                .Select(i => ReplayRecord.Create(i < 2 ? "Bootstrap" : "Event",
                    new { Index = i, Payload = Payload(i) })).ToArray();
            await writer.Append(batch, cancel);
        }
        if (writer.Sequence != count) throw new Exception("Fixture append head mismatch");
        seedClock.Stop();
        var restoreClock = Stopwatch.StartNew();

        state.Enabled = true;
        int connectionBaseline = connections;
        var recovered = new DurableReplayJournal(session, stream);
        int seen = 0;
        long peakManagedSample = 0;
        await foreach (var row in recovered.Restore(cancel))
        {
            if (seen >= count || row.Kind != (seen < 2 ? "Bootstrap" : "Event") ||
                row.Data.GetProperty("Index").GetInt32() != seen ||
                row.Data.GetProperty("Payload").GetString() != Payload(seen))
                throw new Exception("Record loss, corruption, duplication or reordering");
            seen++;
            if ((seen & 4095) == 0) peakManagedSample = Math.Max(peakManagedSample, GC.GetTotalMemory(false));
        }
        restoreClock.Stop();
        if (seen != count || recovered.Sequence != count || !state.Dropped)
            throw new Exception("Restore or forced disconnection incomplete");
        int expectedLimit = legacy ? 128 : 512;
        if (state.Requests[0] != (0L, 512) ||
            (legacy && !state.Requests.Contains((0L, 128))) ||
            state.Requests.Count(r => r.After == state.DroppedAfter && r.Limit == expectedLimit) != 2 ||
            state.Requests.Skip(1).Any(r => r.Limit != expectedLimit) ||
            connections - connectionBaseline < (legacy ? 2 : 1))
            throw new Exception("Wrong fallback, cursor or connection recovery");
        state.Enabled = false;
        await recovered.Append(new[] { ReplayRecord.Create("Event", new { Index = count, Payload = "tail" }) }, cancel);
        if (recovered.Sequence != count + 1) throw new Exception("Restore append cursor mismatch");
        var tail = await session.Client.ReadJournal(stream, count, 128, cancel);
        if (tail.GetProperty("head").GetInt64() != count + 1 ||
            tail.GetProperty("records").GetArrayLength() != 1 ||
            tail.GetProperty("records")[0].GetProperty("record").GetProperty("Data").GetProperty("Index").GetInt32() != count)
            throw new Exception("Durable tail mismatch");
        Console.WriteLine($"F3M_BULK_RESTORE_PASS legacy={legacy} records={seen} reads={state.Requests.Count} reconnects={connections - connectionBaseline} dropped_after={state.DroppedAfter} head={recovered.Sequence} seed_ms={seedClock.ElapsedMilliseconds} restore_ms={restoreClock.ElapsedMilliseconds} peak_process_rss_bytes={Process.GetCurrentProcess().PeakWorkingSet64} sampled_managed_bytes={peakManagedSample}");
    }

    private sealed class ReadState
    {
        public bool Enabled, Dropped;
        public long DroppedAfter;
        public readonly List<(long After, int Limit)> Requests = new();
    }
    private sealed class DropReadReply(ReadState state) : IPortfolioWire
    {
        private readonly LoopbackWire socket = new();
        public Task Connect(Uri endpoint, CancellationToken cancel) => socket.Connect(endpoint, cancel);
        public async Task<string> RoundTrip(string payload, CancellationToken cancel)
        {
            using var doc = JsonDocument.Parse(payload);
            var root = doc.RootElement;
            bool read = state.Enabled && root.GetProperty("type").GetString() == "journal_read";
            long after = read ? root.GetProperty("after").GetInt64() : 0;
            if (read) state.Requests.Add((after, root.GetProperty("limit").GetInt32()));
            var response = await socket.RoundTrip(payload, cancel);
            if (read && after > 0 && !state.Dropped)
            {
                state.Dropped = true;
                state.DroppedAfter = after;
                socket.Dispose();
                throw new IOException("Synthetic journal-read response loss");
            }
            return response;
        }
        public void Dispose() => socket.Dispose();
    }
}
