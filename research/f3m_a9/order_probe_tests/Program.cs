using Rizan.Research;

static void Require(bool passed, string test)
{
    if (!passed) throw new InvalidOperationException(test);
    Console.WriteLine($"PASS {test}");
}

Require(OrderAdmission.IsApprovedAccount(false, false, false, true, "FP Markets", 123, "123"),
    "matching local hedged FP Markets DEMO");
Require(!OrderAdmission.IsApprovedAccount(true, false, false, true, "FP Markets", 123, "123"), "LIVE exclusion");
Require(!OrderAdmission.IsApprovedAccount(false, true, false, true, "FP Markets", 123, "123"), "backtest exclusion");
Require(!OrderAdmission.IsApprovedAccount(false, false, true, true, "FP Markets", 123, "123"), "cloud exclusion");
Require(!OrderAdmission.IsApprovedAccount(false, false, false, false, "FP Markets", 123, "123"), "netted exclusion");
Require(!OrderAdmission.IsApprovedAccount(false, false, false, true, "Other broker", 123, "123"), "broker mismatch");
Require(!OrderAdmission.IsApprovedAccount(false, false, false, true, "FP Markets", 123, "124"), "account mismatch");
Require(OrderAdmission.IsApprovedMargin(100, 45, 55, 5), "exact 50 percent margin");
Require(!OrderAdmission.IsApprovedMargin(100, 45, 55, 5.01), "margin above 50 percent");
Require(!OrderAdmission.IsApprovedMargin(100, 5, 1, 2), "free margin");
Require(!OrderAdmission.IsApprovedMargin(100, 5, 95, double.NaN), "invalid estimate");
Require(OrderAdmission.IsRequestId("RUN01") && !OrderAdmission.IsRequestId("A/2")
    && !OrderAdmission.IsRequestId(""), "safe one-time ID");

var directory = Directory.CreateTempSubdirectory();
try
{
    var path = Path.Combine(directory.FullName, "order.bin");
    var claims = 0;
    Parallel.For(0, 12, _ =>
    {
        try
        {
            OrderAdmission.Claim(path);
            Interlocked.Increment(ref claims);
        }
        catch (IOException) when (File.Exists(path))
        {
            // An earlier attempt owns the ID.
        }
    });
    Require(claims == 1 && File.ReadAllBytes(path).SequenceEqual(new byte[] { 1 }), "one durable claim");
}
finally
{
    directory.Delete(recursive: true);
}
