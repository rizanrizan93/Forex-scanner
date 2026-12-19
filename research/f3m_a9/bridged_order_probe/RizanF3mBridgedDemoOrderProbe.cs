using System.Globalization;
using System.Text.Json;
using cAlgo.API;
using cAlgo.API.Internals;
using Rizan.F3m;

namespace Rizan.Research;

public enum BridgedDemoSide { Unset, Buy, Sell }

[Robot(TimeZone = TimeZones.UTC, AccessRights = AccessRights.None)]
public sealed class RizanF3mBridgedDemoOrderProbe : Robot
{
    [Parameter("Arm one bridged DEMO order", DefaultValue = false)]
    public bool Armed { get; set; }

    [Parameter("Expected DEMO account", DefaultValue = "")]
    public string ExpectedAccount { get; set; } = "";

    [Parameter("Isolated portfolio WSS URL", DefaultValue = "")]
    public string Endpoint { get; set; } = "";

    [Parameter("Portfolio bridge token", DefaultValue = "", IsValueVisibleInTitle = false)]
    public string Token { get; set; } = "";

    [Parameter("One-time ID (A–Z / 0–9)", DefaultValue = "")]
    public string RequestId { get; set; } = "";

    [Parameter("Side", DefaultValue = BridgedDemoSide.Unset)]
    public BridgedDemoSide Side { get; set; }

    [Parameter("Stop loss (pips)", DefaultValue = 0)]
    public double StopLossPips { get; set; }

    [Parameter("Take profit (pips)", DefaultValue = 0)]
    public double TakeProfitPips { get; set; }

    private readonly CancellationTokenSource _stopped = new();

    protected override void OnStart() => _ = RunAsync();

    protected override void OnStop() => _stopped.Cancel();

    private bool ApprovedAccount() => OrderAdmission.IsApprovedAccount(Account.IsLive, IsBacktesting,
        Application.EnvironmentType == EnvironmentType.Cloud, Account.AccountType == AccountType.Hedged,
        Account.BrokerName ?? "", Account.Number, ExpectedAccount);

    private bool ValidMarket(string label, TradeType side, double volume) =>
        SymbolName is "XAUUSD" or "EURUSD" or "BTCUSD"
        && Symbol.MarketHours.IsOpened()
        && OrderAdmission.IsPositive(Symbol.Bid) && OrderAdmission.IsPositive(Symbol.Ask) && Symbol.Ask >= Symbol.Bid
        && OrderAdmission.IsPositive(volume) && volume == Symbol.VolumeInUnitsMin
        && volume <= Symbol.VolumeInUnitsMax && volume == Symbol.NormalizeVolumeInUnits(volume, RoundingMode.ToNearest)
        && OrderAdmission.IsApprovedMargin(Account.Equity, Account.Margin, Account.FreeMargin,
            Symbol.GetEstimatedMargin(side, volume))
        && !Positions.Any(p => p.Label == label) && !PendingOrders.Any(p => p.Label == label)
        && !History.Any(p => p.Label == label);

    private async Task RunAsync()
    {
        string stage = "ACCOUNT_AND_MARKET";
        try
        {
            var id = RequestId.Trim();
            if (!Armed || !ApprovedAccount() || !OrderAdmission.IsRequestId(id)
                || Side is not (BridgedDemoSide.Buy or BridgedDemoSide.Sell)
                || !OrderAdmission.IsPositive(StopLossPips) || !OrderAdmission.IsPositive(TakeProfitPips))
                throw new InvalidOperationException("BRIDGED_DEMO_NOT_ARMED");

            var side = Side == BridgedDemoSide.Buy ? TradeType.Buy : TradeType.Sell;
            var label = $"F3MBRIDGE{id}";
            var number = Account.Number;
            var volume = Symbol.VolumeInUnitsMin;
            if (!ValidMarket(label, side, volume))
                throw new InvalidOperationException("BRIDGED_DEMO_PRECHECK_FAILED");

            var endpoint = new Uri(Endpoint);
            using var connection = new PortfolioRecoveryConnection(_ => OnAlgoThread(() =>
                new PortfolioBridgeClient(endpoint, TimeSpan.FromSeconds(5),
                    new AlgoPortfolioWire(action => OnAlgoThread(() => { action(); return true; })))),
                number.ToString(CultureInfo.InvariantCulture), Token);
            var cancelled = _stopped.Token;
            stage = "BRIDGE_HELLO";
            var ready = await connection.Reconnect(cancelled);
            var client = connection.Client;
            // An operator-driven probe may initialize only a fresh isolated DEMO portfolio.
            if (ready.GetProperty("revision").GetInt64() != 0 ||
                ready.GetProperty("pending").ValueKind != JsonValueKind.Null)
                throw new InvalidOperationException("BRIDGED_DEMO_REQUIRES_FRESH_TEST_STATE");

            stage = "CHECKPOINT_SAVE";
            long revision = await client.Save(0, 1, new
            {
                Schema = 1, AccountNumber = number, Revision = 1,
                ContractHash = PortfolioBridgeClient.FrozenNative, ExecutionModel = "F3M_NATIVE_WARM_RECOVERY_V1",
                Purpose = "DEMO_ORDER_PROBE",
            }, cancelled);

            stage = "QUOTE_AND_MARGIN";
            var intent = await OnAlgoThread(() =>
            {
                if (!ApprovedAccount() || Account.Number != number || !ValidMarket(label, side, volume))
                    throw new InvalidOperationException("BRIDGED_DEMO_MARKET_CHANGED");
                return new OrderIntent(label, SymbolName, side == TradeType.Buy ? "BUY" : "SELL", volume,
                    StopLossPips, TakeProfitPips, Account.Equity, Account.Margin,
                    Symbol.GetEstimatedMargin(side, volume), Account.FreeMargin,
                    DateTime.SpecifyKind(Server.TimeInUtc, DateTimeKind.Utc), revision);
            });
            stage = "RESERVE_AND_SUBMIT";
            DateTime? closedUtc = null;
            var result = await new PortfolioOrderRouter(client).Submit(intent, reserved =>
                OnAlgoThread(() =>
                {
                    var submitted = SubmitAfterReservation(reserved, side, number);
                    closedUtc = submitted.ClosedUtc;
                    return submitted.PositionId;
                }), cancelled);
            if (result.PositionId is long positionId && closedUtc is DateTime closed)
            {
                stage = "BROKER_CLOSE_JOURNAL";
                await client.RecordClose(label, positionId, closed, cancelled);
                var events = await connection.ReadEvents(0, 16, cancelled);
                if (!events.EnumerateArray().Any(entry => entry.GetProperty("id").GetString() == label
                    && entry.GetProperty("kind").GetString() == "POSITION_CLOSED"))
                    throw new InvalidOperationException("BRIDGED_DEMO_CLOSE_EVENT_MISSING");
            }
            if (result.Status == PortfolioOrderStatus.ReconciliationRequired)
                throw new InvalidOperationException("BRIDGED_DEMO_RECONCILIATION_REQUIRED");
        }
        catch (Exception error)
        {
            BeginInvokeOnMainThread(() => Print("F3M BRIDGED DEMO STOP {0} {1}", stage, error.GetType().Name));
        }
        finally
        {
            BeginInvokeOnMainThread(Stop);
        }
    }

    private (long? PositionId, DateTime? ClosedUtc) SubmitAfterReservation(OrderIntent intent, TradeType side, long account)
    {
        var age = Server.TimeInUtc - intent.ObservedUtc;
        if (!Armed || !ApprovedAccount() || Account.Number != account || SymbolName != intent.Symbol
            || age < TimeSpan.Zero || age > TimeSpan.FromSeconds(10)
            || !ValidMarket(intent.Id, side, intent.Units))
        {
            Print("F3M BRIDGED DEMO NO_SUBMIT {0}", intent.Id);
            return (null, null);
        }

        var entry = ExecuteMarketOrder(side, SymbolName, intent.Units, intent.Id, intent.StopPips, intent.TargetPips);
        if (!entry.IsSuccessful || entry.Position is not { } position || position.SymbolName != intent.Symbol
            || position.Label != intent.Id || position.TradeType != side)
        {
            Print("F3M BRIDGED DEMO RECONCILE_REQUIRED {0}", intent.Id);
            throw new InvalidOperationException("BRIDGED_DEMO_OPEN_UNCONFIRMED");
        }

        Print("F3M BRIDGED DEMO OPEN_CONFIRMED {0} {1}", intent.Id, position.Id);
        var closed = ClosePosition(position);
        Print("F3M BRIDGED DEMO {0} {1}", closed.IsSuccessful ? "CLOSE_CONFIRMED" : "CLOSE_UNCONFIRMED", intent.Id);
        return (position.Id, closed.IsSuccessful ? DateTime.SpecifyKind(Server.TimeInUtc, DateTimeKind.Utc) : null);
    }

    private Task<T> OnAlgoThread<T>(Func<T> action)
    {
        var completion = new TaskCompletionSource<T>(TaskCreationOptions.RunContinuationsAsynchronously);
        BeginInvokeOnMainThread(() =>
        {
            if (_stopped.IsCancellationRequested)
            {
                completion.TrySetCanceled();
                return;
            }
            try { completion.TrySetResult(action()); }
            catch (Exception error) { completion.TrySetException(error); }
        });
        return completion.Task.WaitAsync(_stopped.Token);
    }
}
