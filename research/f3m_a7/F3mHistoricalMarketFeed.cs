using System;

// A frame describes one minute in the frozen OHLC execution model. It carries
// the prior physical XAU row even when the idle scheduler skipped that row.
readonly record struct F3mHistoricalMinute(
    DateTime At, Row? Xau, Row? Eur, Row? Btc, Row? PreviousXau);

sealed class F3mHistoricalMarketFeed
{
    readonly Data xau;
    readonly Data eur;
    readonly Data btc;
    readonly DateTime[] signalTimes;
    readonly DateTime cutoff;
    int xauIndex, eurIndex, btcIndex, signalIndex;

    public F3mHistoricalMarketFeed(Data xau, Data eur, Data btc, DateTime start,
        DateTime cutoff, DateTime[] signalTimes)
    {
        this.xau = xau;
        this.eur = eur;
        this.btc = btc;
        this.signalTimes = signalTimes;
        this.cutoff = cutoff;
        Seek(start);
    }

    // The archived replay clock advances only at active or scheduled minutes.
    // Keeping this policy outside Simulation preserves sparse curve/selector
    // sampling and makes the historical dependency explicit.
    public bool TryTakeNext(bool walletIdle, out F3mHistoricalMinute minute)
    {
        while (true)
        {
            var nextXau = NextTime(xau, xauIndex);
            var nextEur = NextTime(eur, eurIndex);
            var nextBtc = NextTime(btc, btcIndex);
            var at = nextXau < nextEur ? nextXau : nextEur;
            if (nextBtc < at) at = nextBtc;
            if (at >= cutoff) break;

            if (walletIdle)
            {
                while (signalIndex < signalTimes.Length && signalTimes[signalIndex] < at)
                    signalIndex++;
                if (signalIndex == signalTimes.Length) break;
                if (signalTimes[signalIndex] > at)
                {
                    Seek(signalTimes[signalIndex]);
                    continue;
                }
            }

            var previousXau = xauIndex > 0 ? (Row?)xau.Rows[xauIndex - 1] : null;
            minute = new F3mHistoricalMinute(at,
                nextXau == at ? xau.Rows[xauIndex++] : null,
                nextEur == at ? eur.Rows[eurIndex++] : null,
                nextBtc == at ? btc.Rows[btcIndex++] : null,
                previousXau);
            return true;
        }

        minute = default;
        return false;
    }

    void Seek(DateTime at)
    {
        xauIndex = xau.Lower(at);
        eurIndex = eur.Lower(at);
        btcIndex = btc.Lower(at);
    }

    static DateTime NextTime(Data data, int index) =>
        index < data.Rows.Length ? data.Rows[index].At : DateTime.MaxValue;
}
