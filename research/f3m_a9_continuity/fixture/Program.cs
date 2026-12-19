using Rizan.Research;
var t = new DateTime(2026, 12, 1, 12, 0, 0, DateTimeKind.Utc);
var syms = new[] {"XAUUSD", "EURUSD", "BTCUSD"};
int passes = 0;
void Check(bool ok, string desc)
{
    if (!ok) throw new Exception(desc);
    passes++;
    Console.WriteLine("PASS " + desc);
}
void Reject(Action x, string desc)
{
    try { x(); }
    catch (Exception) { Check(true, desc); return; }
    throw new Exception("Unexpected success: " + desc);
}
var s = ContinuitySnapshot.Open(null, syms, t);
var f = s.Feeds[0];
Check(s.Sessions == 1 && s.Feeds.Length == 3, "three isolated feeds");
Check(!f.ObserveBar(t, t, 1, 2, 1, 2), "unfinished bar rejected");
Check(f.ObserveBar(t, t.AddMinutes(1), 1, 2, 1, 2), "closed bar accepted");
Check(!f.ObserveBar(t, t.AddMinutes(1), 1, 2, 1, 2) && f.DuplicateBars == 1, "duplicate bar rejected");
Check(!f.ObserveBar(t.AddMinutes(-1), t.AddMinutes(1), 1, 2, 1, 2) && f.RegressedBars == 1, "late bar rejected");
Check(!f.ObserveBar(t.AddMinutes(1), t.AddMinutes(2), 3, 2, 1, 2), "invalid OHLC rejected");
Check(f.ObserveBar(t.AddMinutes(4), t.AddMinutes(5), 1, 2, 1, 2) && f.MissingCalendarMinutes == 3, "gap detected");
Check(f.ObserveQuote(t.AddMinutes(5), t.AddMinutes(5), 1, 2), "quote accepted");
Check(!f.ObserveQuote(t.AddMinutes(6), t.AddMinutes(5), 1, 2), "future quote rejected");
Check(!f.ObserveQuote(t.AddMinutes(4), t.AddMinutes(5), 1, 2), "late quote rejected");
Check(!f.ObserveQuote(t.AddMinutes(5), t.AddMinutes(5), 2, 1), "crossed quote rejected");
Check(s.Feeds[1].AcceptedBars == 0, "cross symbol state isolated");
var reopened = ContinuitySnapshot.Open(s.Encode(), syms, t.AddMinutes(6));
Check(reopened.Sessions == 2 && reopened.Feeds[0].AcceptedBars == 2, "snapshot restart restores watermark");
Check(!reopened.Feeds[0].ObserveBar(t.AddMinutes(4), t.AddMinutes(6), 1, 2, 1, 2), "duplicate after restart rejected");
Check(reopened.Feeds[0].ObserveBar(t.AddMinutes(6), t.AddMinutes(7), 1, 2, 1, 2) && reopened.Feeds[0].MissingCalendarMinutes == 4, "post restart gap counted");
Reject(() => ContinuitySnapshot.Open("corrupt", syms, t.AddMinutes(7)), "corrupt snapshot rejected");
Reject(() => ContinuitySnapshot.Open(s.Encode(), syms.Reverse().ToArray(), t.AddMinutes(7)), "changed symbol configuration rejected");
Reject(() => ContinuitySnapshot.Open(s.Encode(), syms, t), "clock rollback rejected");
Console.WriteLine($"F3M_CONTINUITY_FIXTURES {passes}/{passes} PASSED");
