#!/usr/bin/env python3
"""Certify CAAE minute observations independently of the stub's sub-minute clock."""
import argparse
from pathlib import Path

from apply_a7c import change


def apply(root):
    native = root / "native_replay"
    p = native / "CaaeShadowSelector.cs"
    code = change(p.read_text(), "liveDaily.Watermark<at))",
                  "liveDaily.Watermark<at.Date))")
    p.write_text(code)
    p = native / "F3mHistoricalDailyInput.cs"
    code = change(p.read_text(), '''        while (next is string row && nextAt.AddMinutes(1) <= at)''',
                  '''        // A simulated order acknowledgment can move the host into the middle
        // of an M1 interval. Only complete intervals are certified by this feed.
        var certifiedMinute = at.AddTicks(-(at.Ticks % TimeSpan.TicksPerMinute));
        while (next is string row && nextAt.AddMinutes(1) <= certifiedMinute)''')
    code = change(code, "        Feed.Advance(at);", "        Feed.Advance(certifiedMinute);")
    code = change(code, "    public void Dispose() => reader.Dispose();", '''    public static void ExportClosedDays(string xau, DateTime cutoff, string output)
    {
        using var input = new F3mHistoricalDailyInput(xau);
        for (var boundary = input.nextAt.Date.AddDays(1); boundary.AddSeconds(2) < cutoff; boundary = boundary.AddDays(1))
            input.Advance(boundary.AddSeconds(2));
        input.Advance(cutoff);
        File.WriteAllLines(output, input.Feed.Bars.Select(bar =>
            FormattableString.Invariant($"{bar.DayUtc.Ticks},{bar.High:G17},{bar.Close:G17}")));
    }

    public static void SelfTest()
    {
        var path = Path.GetTempFileName();
        try
        {
            File.WriteAllText(path, "timestamp,open,high,low,close,spread,roll,buy_ok,sell_ok\\n"
                + "2019-07-04 23:58:00+00:00,100,101,98,100,0.26,0,1,1\\n"
                + "2019-07-04 23:59:00+00:00,100,104,99,103,0.26,0,1,1\\n");
            var close = new DateTime(2019, 7, 5, 0, 0, 0, DateTimeKind.Utc);
            using var input = new F3mHistoricalDailyInput(path);
            var selector = new CaaeShadowSelector(input.Feed, close.AddDays(-1));
            input.Advance(close.AddSeconds(-30));
            if (input.Feed.Watermark != close.AddMinutes(-1) || input.Feed.Bars.Count != 0)
                throw new InvalidOperationException("CAAE exposed a day before the last minute closed");
            selector.Advance(close.AddSeconds(-30), 100, false, 1000);
            try
            {
                selector.Advance(close, 100, false, 1000);
                throw new Exception("CAAE allowed a decision before the prior day was certified");
            }
            catch (InvalidOperationException error) when (error.Message == "A4_UNCERTIFIED_DAILY_FEED") { }
            input.Advance(close.AddSeconds(2));
            if (input.Feed.Watermark != close || input.Feed.Bars.Count != 1)
                throw new InvalidOperationException("CAAE failed to publish a completed day");
            selector.Advance(close.AddSeconds(2), 100, false, 1000);
        }
        finally { File.Delete(path); }
    }

    public void Dispose() => reader.Dispose();''')
    p.write_text(code)
    p = native / "Replay.cs"
    code = change(p.read_text(), 'F3mWalletEvidence.SelfTest();return;',
                  'F3mWalletEvidence.SelfTest();F3mHistoricalDailyInput.SelfTest();Console.WriteLine("A7C PASS CAAE sub-minute boundary");return;')
    anchor = 'if(args.Length==1&&args[0]=="--f3m-a7c-evidence-selftest")'
    code = change(code, anchor, '''if(args.Length==4&&args[0]=="--f3m-a7c-caae-archive"){
    var cutoff=DateTimeOffset.Parse(args[2],CultureInfo.InvariantCulture).UtcDateTime;
    F3mHistoricalDailyInput.ExportClosedDays(args[1],cutoff,args[3]);return;
}
''' + anchor)
    p.write_text(code)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
