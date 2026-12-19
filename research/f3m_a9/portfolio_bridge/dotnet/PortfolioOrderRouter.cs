namespace Rizan.F3m;

internal enum PortfolioOrderStatus
{
    NoSubmission,
    PositionConfirmed,
    ReconciliationRequired,
}

internal readonly record struct PortfolioOrderResult(PortfolioOrderStatus Status, long? PositionId = null);

internal sealed class PortfolioOrderRouter
{
    private readonly PortfolioBridgeClient _bridge;

    public PortfolioOrderRouter(PortfolioBridgeClient bridge) => _bridge = bridge;

    // The broker callback performs final account, quote and margin checks on the broker thread.
    // Null means the callback can prove the order was never sent. An uncertain result must throw.
    public async Task<PortfolioOrderResult> Submit(OrderIntent intent,
        Func<OrderIntent, Task<long?>> submitToBroker, CancellationToken cancel)
    {
        if (!await _bridge.Reserve(intent, cancel))
            return new(PortfolioOrderStatus.ReconciliationRequired);

        cancel.ThrowIfCancellationRequested();
        long? positionId = await submitToBroker(intent);
        if (positionId is null)
        {
            await _bridge.Resolve(intent.Id, "REJECTED_CONFIRMED", null, cancel);
            return new(PortfolioOrderStatus.NoSubmission);
        }

        if (positionId <= 0)
            throw new InvalidDataException("Broker returned an invalid position ID");

        await _bridge.Resolve(intent.Id, "POSITION_CONFIRMED", positionId, cancel);
        return new(PortfolioOrderStatus.PositionConfirmed, positionId);
    }
}
