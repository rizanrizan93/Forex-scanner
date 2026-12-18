#!/usr/bin/env python3
"""Run independent historical shadow wallets in parallel behind UTC day barriers."""
import argparse
from pathlib import Path

from apply_a7c import change


def apply(root):
    native = root / "native_replay"
    path = native / "SeedController.cs"
    body = change(path.read_text(),
                  "  if(Joint||caae==null)return;\n  if(historicalDaily!=null",
                  '''  if(Joint||caae==null)return;
  if(historicalDaily==null||ownsDaily){ApplyCaae(at,idle);return;}
  lock(historicalDaily)ApplyCaae(at,idle);
 }
 void ApplyCaae(DateTime at,bool idle){
  if(historicalDaily!=null''')
    body = change(body,
                  "  bool next=caae.Advance(host.Server.TimeInUtc,host.Account.Equity,caaeGrowth,Goal);",
                  "  bool next=caae!.Advance(host.Server.TimeInUtc,host.Account.Equity,caaeGrowth,Goal);")
    path.write_text(body)
    path = native / "F3mHistoricalWallets.cs"
    body = change(path.read_text(), "F3mWalletArm[]? Medium = null);",
                  "F3mWalletArm[]? Medium = null, int ShadowWorkers = 1);")
    body = change(body, "    sealed class Wallet(NativeArmContext context", '''    sealed class BufferedEvidence(Action<DateTime, string, double> publish)
    {
        readonly List<(DateTime At, string Kind, double Value)> events = new();
        public void Receive(DateTime at, string kind, double value) => events.Add((at, kind, value));

        public void Publish()
        {
            foreach (var item in events) publish(item.At, item.Kind, item.Value);
            events.Clear();
        }
    }

    sealed class Wallet(NativeArmContext context''')
    body = change(body, "        public void Advance() => context.Run(() => simulation.AdvanceMarket(Next));",
                  '''        bool batchReady;
        public DateTime NextBatchTime => batchReady ? Next.At : DateTime.MaxValue;

        void ReadNextBatchMinute()
        {
            batchReady = feed.TryTakeNext(simulation.HistoricalWalletIdle, out var minute);
            Next = minute;
        }

        public void BeginBatches() => context.Run(ReadNextBatchMinute);

        public long AdvanceBatch(DateTime throughExclusive)
        {
            long count = 0;
            context.Run(() =>
            {
                while (batchReady && Next.At < throughExclusive)
                {
                    simulation.AdvanceMarket(Next);
                    ReadNextBatchMinute();
                    count++;
                }
            });
            return count;
        }

        public void Advance() => context.Run(() => simulation.AdvanceMarket(Next));''')
    body = change(body, "        var wallets = new List<Wallet>();",
                  '''        if (manifest.ShadowWorkers < 1 || manifest.ShadowWorkers > 8)
            throw new InvalidDataException("Historical shadow workers must be between 1 and 8");
        bool batched = manifest.ShadowWorkers > 1;
        var buffers = new List<BufferedEvidence>();
        var wallets = new List<Wallet>();''')
    body = change(body, "            var wallet = Prepare(manifest, arm, output, i,",
                  '''            if (batched && callback is not null)
            {
                var buffer = new BufferedEvidence(callback);
                buffers.Add(buffer);
                callback = buffer.Receive;
            }
            var wallet = Prepare(manifest, arm, output, i,''')
    body = change(body, "            wallet.Schedule(queue);", "            if (!batched) wallet.Schedule(queue);")
    body = change(body, "        while (queue.Count > 0 || medium.Count > 0)",
                  '''        if (batched)
            (frames, mediumFrames) = ReplayBatches(wallets, buffers, medium, evidence, manifest.ShadowWorkers);
        while (queue.Count > 0 || medium.Count > 0)''')
    body = change(body, "    static string Mode(F3mWalletArm arm)", '''    static (long Shadow, long Medium) ReplayBatches(List<Wallet> wallets, List<BufferedEvidence> buffers,
        PriorityQueue<Wallet, (DateTime At, int Index)> medium, F3mWalletEvidence? evidence, int workers)
    {
        foreach (var wallet in wallets) wallet.BeginBatches();
        var options = new ParallelOptions { MaxDegreeOfParallelism = workers };
        long shadowFrames = 0, mainFrames = 0;
        while (true)
        {
            var first = wallets.Min(wallet => wallet.NextBatchTime);
            if (medium.TryPeek(out _, out var main) && main.At < first) first = main.At;
            if (first == DateTime.MaxValue) break;
            var dayEnd = first.Date.AddDays(1);
            Parallel.ForEach(wallets, options, wallet =>
            {
                if (wallet.NextBatchTime < dayEnd)
                    Interlocked.Add(ref shadowFrames, wallet.AdvanceBatch(dayEnd));
            });
            // Order is stable within each wallet. The evidence coordinator
            // independently sorts all observations by their known timestamp.
            foreach (var buffer in buffers) buffer.Publish();
            while (medium.TryPeek(out var wallet, out var time) && time.At < dayEnd)
            {
                medium.Dequeue();
                evidence!.Certify(time.At);
                wallet.Advance();
                wallet.Schedule(medium);
                mainFrames++;
            }
        }
        return (shadowFrames, mainFrames);
    }

    static string Mode(F3mWalletArm arm)''')
    path.write_text(body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
