using System.Globalization;
using cAlgo.API;
using cAlgo.API.Internals;

namespace Rizan.Research;

public enum DemoOrderSide { Unset, Buy, Sell }

[Robot(TimeZone = TimeZones.UTC, AccessRights = AccessRights.None)]
public sealed class RizanF3mDemoOrderProbe : Robot
{
    [Parameter("Arm one DEMO round trip", DefaultValue = false)]
    public bool Armed { get; set; }

    [Parameter("Expected DEMO account", DefaultValue = "")]
    public string ExpectedAccount { get; set; } = "";

    [Parameter("One-time ID (A–Z / 0–9)", DefaultValue = "")]
    public string RequestId { get; set; } = "";

    [Parameter("Side", DefaultValue = DemoOrderSide.Unset)]
    public DemoOrderSide Side { get; set; }

    [Parameter("Stop loss (pips)", DefaultValue = 0)]
    public double StopLossPips { get; set; }

    [Parameter("Take profit (pips)", DefaultValue = 0)]
    public double TakeProfitPips { get; set; }

    protected override void OnStart()
    {
        try
        {
            if (!Armed)
            {
                Print("F3M_DEMO_ORDER DISARMED");
                return;
            }

            if (!OrderAdmission.IsApprovedAccount(Account.IsLive, IsBacktesting,
                Application.EnvironmentType == EnvironmentType.Cloud, Account.AccountType == AccountType.Hedged,
                Account.BrokerName ?? "",
                Account.Number, ExpectedAccount))
            {
                Print("F3M_DEMO_ORDER BLOCKED ACCOUNT");
                return;
            }

            RunOrderTest();
        }
        finally
        {
            Stop();
        }
    }

    private void RunOrderTest()
    {
        var request = RequestId.Trim();
        if (!OrderAdmission.IsRequestId(request) || Side is not (DemoOrderSide.Buy or DemoOrderSide.Sell)
            || !OrderAdmission.IsPositive(StopLossPips) || !OrderAdmission.IsPositive(TakeProfitPips))
        {
            Print("F3M_DEMO_ORDER BLOCKED INPUTS");
            return;
        }

        if (SymbolName is not ("XAUUSD" or "EURUSD" or "BTCUSD")
            || !Symbol.MarketHours.IsOpened() || !OrderAdmission.IsPositive(Symbol.Bid)
            || !OrderAdmission.IsPositive(Symbol.Ask) || Symbol.Ask < Symbol.Bid)
        {
            Print("F3M_DEMO_ORDER BLOCKED SYMBOL_OR_SESSION");
            return;
        }

        var side = Side == DemoOrderSide.Buy ? TradeType.Buy : TradeType.Sell;
        var volume = Symbol.VolumeInUnitsMin;
        if (!OrderAdmission.IsPositive(volume) || volume > Symbol.VolumeInUnitsMax
            || volume != Symbol.NormalizeVolumeInUnits(volume, RoundingMode.ToNearest)
            || !OrderAdmission.IsApprovedMargin(Account.Equity, Account.Margin,
                Account.FreeMargin, Symbol.GetEstimatedMargin(side, volume)))
        {
            Print("F3M_DEMO_ORDER BLOCKED VOLUME_OR_MARGIN");
            return;
        }

        var label = $"F3MDEMO{request}";
        if (Positions.Any(position => position.Label == label)
            || PendingOrders.Any(order => order.Label == label)
            || History.Any(trade => trade.Label == label))
        {
            Print("F3M_DEMO_ORDER BLOCKED EXISTING_BROKER_LABEL {0}", label);
            return;
        }

        try
        {
            OrderAdmission.Claim($"claim-{Account.Number.ToString(CultureInfo.InvariantCulture)}-{label}.bin");
        }
        catch (Exception error)
        {
            Print("F3M_DEMO_ORDER BLOCKED CLAIM {0} {1}", label, error.GetType().Name);
            return;
        }

        try
        {
            var entry = ExecuteMarketOrder(side, SymbolName, volume, label, StopLossPips, TakeProfitPips);
            if (!entry.IsSuccessful || entry.Position is not { } position || position.Label != label
                || position.SymbolName != SymbolName || position.TradeType != side)
            {
                Print("F3M_DEMO_ORDER OPEN_UNCONFIRMED {0} {1}", label, entry.Error);
                return;
            }

            Print("F3M_DEMO_ORDER OPEN_CONFIRMED {0} {1} {2} protected={3}", label, position.Id,
                position.VolumeInUnits, position.StopLoss.HasValue && position.TakeProfit.HasValue);
            var exit = ClosePosition(position);
            Print("F3M_DEMO_ORDER {0} {1} {2}", exit.IsSuccessful ? "CLOSE_CONFIRMED" : "CLOSE_UNCONFIRMED",
                label, exit.Error);
        }
        catch (Exception error)
        {
            Print("F3M_DEMO_ORDER RECONCILE_REQUIRED {0} {1}", label, error.GetType().Name);
        }
    }
}
