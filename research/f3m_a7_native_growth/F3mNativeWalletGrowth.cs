using Rizan.Portfolio;

static class F3mNativeWalletGrowth
{
    public static Tape Eur(Data data)
    {
        var input = new F3mEurGrowth();
        var points = new Dictionary<DateTime, SignalPoint>();
        foreach (var row in data.Rows)
        {
            if (input.Open(row.At, row.Open) is { } point) points.Add(row.At, point);
            input.Close(row, row.At.AddMinutes(1));
        }
        return new Tape(points, new());
    }
}
