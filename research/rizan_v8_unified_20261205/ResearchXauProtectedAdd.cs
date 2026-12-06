#if REPLAY
using cAlgo.API;

namespace Rizan.Portfolio.Xau;

public abstract partial class RizanRobot
{
    internal string? ResearchProtectedAddMode { get; set; }
    internal Action<string,int>? ResearchProtectedAddAudit { get; set; }

    internal void ResearchProtectWinner(Basket basket, DateTime completedAt, double closedBid, DateTime now)
    {
        if (ResearchProtectedAddMode == null || basket.Origin != EntryFamilies.Incumbent ||
            basket.QueueStage >= 0 || basket.NextStage > 1 || basket.Accepted[0] < 1 ||
            _state.Quarantined || _state.PendingLabel != "" || now >= basket.ExitUtc ||
            now >= basket.AtUtc.AddMinutes(ExecutionContract.AddMinutes))
            return;

        if (completedAt > now || completedAt.AddMinutes(-5) < basket.AtUtc || !FrozenCore.Finite(closedBid))
            return;

        double initialDistance = basket.Side * (basket.Entry - basket.Stop);
        double spread = Symbol.Ask - Symbol.Bid;
        double closedPrice = closedBid + (basket.Side < 0 ? spread : 0);
        double executableExit = basket.Side > 0 ? Symbol.Bid : Symbol.Ask;
        if (initialDistance <= 0 || !FrozenCore.Finite(initialDistance) || spread < 0 || spread > 1.5 ||
            basket.Side * (closedPrice - basket.Entry) < initialDistance ||
            basket.Side * (executableExit - basket.Entry) < initialDistance)
            return;

        var positions = Owned;
        if (positions.Length == 0 || positions.Any(p => p.StopLoss == null ||
            Math.Abs(p.StopLoss.Value - basket.Stop) > Symbol.TickSize * 1.1 || p.TakeProfit != basket.Target ||
            (p.TradeType == TradeType.Buy ? 1 : -1) != basket.Side))
            return;

        double tighterStop = basket.Entry - basket.Side * .25 * initialDistance;
        double releasedRisk = positions.Sum(p => p.VolumeInUnits * basket.Side * (tighterStop - p.StopLoss!.Value));
        if (!FrozenCore.Finite(releasedRisk) || releasedRisk <= 0)
            return;

        foreach (var position in positions)
        {
            var ack = ModifyPosition(position,tighterStop,basket.Target,ProtectionType.Absolute);
            if (!ack.IsSuccessful || position.StopLoss != tighterStop || position.TakeProfit != basket.Target)
                throw new InvalidOperationException("CP75_PROTECTION_NOT_ACKNOWLEDGED");
        }

        basket.Stop = tighterStop;
        basket.NextStage = ExecutionContract.Stages;
        ResearchProtectedAddAudit?.Invoke("Protected",1);
        if (ResearchProtectedAddMode == "scale")
        {
            basket.ResearchProtectedStageBudget = releasedRisk * .5;
            var side = basket.Side > 0 ? TradeType.Buy : TradeType.Sell;
            var fill = Quote(basket.Side) + basket.Side * ExecutionContract.Slip;
            int wanted = GeometryOk(basket,fill) ? FrozenCore.StageWanted(ExecutionContract,basket,1,fill,
                Account.Equity,Account.FreeMargin,Symbol.GetEstimatedMargin(side,Contract.ChildUnits),Account.Margin) : 0;
            wanted = RP.SafeQuantity(wanted);
            if (wanted > 0)
            {
                basket.QueueStage = 1;
                basket.QueueRemaining = wanted;
                ResearchProtectedAddAudit?.Invoke("AddQueue",1);
                ResearchProtectedAddAudit?.Invoke("RequestedVirtualChildren",wanted);
            }
        }
        Changed();
    }
}
#endif
