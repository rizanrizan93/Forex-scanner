readonly record struct F3mBrokerWalletQuote(DateTime At, double Bid, double Ask)
{
    internal void Check(DateTime minute, DateTime observed)
    {
        if (At.Kind != DateTimeKind.Utc || At < minute || At > observed || At >= minute.AddMinutes(1)
            || !double.IsFinite(Bid) || !double.IsFinite(Ask) || Bid <= 0 || Ask < Bid)
            throw new ArgumentException("F3M_INVALID_BROKER_WALLET_QUOTE");
    }

    internal Row OpeningRow(DateTime minute, int roll = 0, bool buyOk = false, bool sellOk = false) =>
        new(minute, Bid, Bid, Bid, Bid, Ask - Bid, roll, buyOk, sellOk);
}

readonly record struct F3mBrokerWalletOpening(DateTime Minute, DateTime Observed,
    F3mBrokerWalletQuote? Xau, F3mBrokerWalletQuote? Eur, F3mBrokerWalletQuote? Btc,
    Row? PreviousXau = null, int XauRoll = 0, bool XauBuyOk = false, bool XauSellOk = false,
    SignalPoint? XauSignal = null, SignalPoint? EurSignal = null, Rizan.Portfolio.BtcSignal? BtcSignal = null,
    int XauConfirmation = 0, Rizan.Portfolio.Xau.ExternalSnapshot? XauSnapshot = null);
