using System.Globalization;

namespace Rizan.Research;

internal static class OrderAdmission
{
    internal static bool IsApprovedAccount(bool isLive, bool isBacktesting, bool isCloud,
        bool isHedged, string broker, long account, string expected)
    {
        var brokerName = new string(broker.Where(char.IsLetterOrDigit).ToArray());
        return !isLive && !isBacktesting && !isCloud && isHedged
            && (brokerName.Contains("FPMARKETS", StringComparison.OrdinalIgnoreCase)
                || brokerName.Contains("FIRSTPRUDENTIALMARKETS", StringComparison.OrdinalIgnoreCase))
            && account > 0 && expected.Trim() == account.ToString(CultureInfo.InvariantCulture);
    }

    internal static bool IsApprovedMargin(double equity, double used, double free, double required) =>
        double.IsFinite(equity) && equity > 0 && double.IsFinite(used) && used >= 0
        && double.IsFinite(free) && double.IsFinite(required) && required > 0
        && required <= free && used + required <= 0.5 * equity;

    internal static bool IsPositive(double value) => double.IsFinite(value) && value > 0;

    internal static bool IsRequestId(string id) =>
        id.Length is >= 1 and <= 20
        && id.All(c => c is >= '0' and <= '9' or >= 'A' and <= 'Z');

    // Keep the claim even if the broker response is lost. Reconcile before a new test.
    internal static void Claim(string path)
    {
        using var claim = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None);
        claim.WriteByte(1);
        claim.Flush(flushToDisk: true);
    }
}
