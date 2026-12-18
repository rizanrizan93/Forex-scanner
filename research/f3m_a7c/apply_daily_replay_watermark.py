#!/usr/bin/env python3
"""Certify CAAE minute observations independently of the stub's sub-minute clock."""
import argparse
from pathlib import Path

from apply_a7c import change


def apply(root):
    native = root / "native_replay"
    p = native / "F3mHistoricalDailyInput.cs"
    code = change(p.read_text(), '''        while (next is string row && nextAt.AddMinutes(1) <= at)''',
                  '''        // A simulated order acknowledgment can move the host into the middle
        // of an M1 interval. Only complete intervals are certified by this feed.
        var certifiedMinute = at.AddTicks(-(at.Ticks % TimeSpan.TicksPerMinute));
        while (next is string row && nextAt.AddMinutes(1) <= certifiedMinute)''')
    code = change(code, "        Feed.Advance(at);", "        Feed.Advance(certifiedMinute);")
    code = change(code, "    public void Dispose() => reader.Dispose();", '''    public static void SelfTest()
    {
        var path = Path.GetTempFileName();
        try
        {
            File.WriteAllText(path, "timestamp,open,high,low,close,spread,roll,buy_ok,sell_ok\\n"
                + "2019-07-04 23:58:00+00:00,100,101,98,100,0.26,0,1,1\\n"
                + "2019-07-04 23:59:00+00:00,100,104,99,103,0.26,0,1,1\\n");
            var close = new DateTime(2019, 7, 5, 0, 0, 0, DateTimeKind.Utc);
            using var input = new F3mHistoricalDailyInput(path);
            input.Advance(close.AddSeconds(-30));
            if (input.Feed.Watermark != close.AddMinutes(-1) || input.Feed.Bars.Count != 0)
                throw new InvalidOperationException("CAAE exposed a day before the last minute closed");
            input.Advance(close.AddSeconds(2));
            if (input.Feed.Watermark != close || input.Feed.Bars.Count != 1)
                throw new InvalidOperationException("CAAE failed to publish a completed day");
        }
        finally { File.Delete(path); }
    }

    public void Dispose() => reader.Dispose();''')
    p.write_text(code)
    p = native / "Replay.cs"
    code = change(p.read_text(), 'F3mWalletEvidence.SelfTest();return;',
                  'F3mWalletEvidence.SelfTest();F3mHistoricalDailyInput.SelfTest();Console.WriteLine("A7C PASS CAAE sub-minute boundary");return;')
    p.write_text(code)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
