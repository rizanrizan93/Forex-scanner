# RIZAN F3 Medium — Cloud journal checkpoint, 19 December 2026

This is a source checkpoint, not a Cloud-ready trading algorithm. Actual Cloud TLS and health connectivity was confirmed in the user's Journal at 2026-12-19 08:48:35.911 UTC. Public VPS service still accepts health only.

Added an append-only SQLite replay journal to the existing portfolio bridge. Batches are atomic, bounded, lease checked, and idempotent after acknowledgment loss. Reads are paginated. Account and stream namespaces are isolated. The .NET asynchronous journal waits for a full restore before allowing append, reconnects after a lost acknowledgment, and refuses further appends after an uncertain failure.

`RizanF3Medium/CloudPortfolioWire.cs` uses the real cTrader `WebSocketClient`, port 25345, with main-thread dispatch and asynchronous waits. The net6.0 project links the shared protocol, recovery and journal sources. No broker call is introduced by this transport component.

## Validation

- Six Python server/journal tests passed, including closing and reopening the actual SQLite database.
- Four C#–Python integration groups passed: protocol, broker gate, reconnect, and durable replay journal ACK loss/restore.
- Native SDK net6.0 build passed with zero errors and 13 nullable warnings in native replay sources.
- All 15 existing native port integration groups passed after linking the new transport.
- No new journal/authenticated session test has run on actual cTrader Cloud or the public VPS.

Commands from the checkpoint root (`dotnet` must be available):

```
python -m pip install pytest websockets==15.0.1
cd repo
python -m pytest research/f3m_a9/portfolio_bridge/test_server.py research/f3m_a9/portfolio_bridge/test_journal.py -q
dotnet build research/f3m_a9/portfolio_bridge/dotnet/PortfolioBridgeLoopback.csproj -c Release
python -m research.f3m_a9.portfolio_bridge.loopback_check /absolute/path/to/dotnet /absolute/path/to/PortfolioBridgeLoopback.dll
cd ..
dotnet build RizanF3Medium/RizanF3Medium.csproj -c Release
dotnet run --project port-tests/F3mPortTests.csproj -c Release -- PORT_TEST_RESULTS.json
```

## Exact remaining work

1. `RizanF3MediumRobot.OnStart` still constructs local `BrokerJournal`; replace this with the Cloud journal. Existing broker callbacks are synchronous. Use an asynchronous coordinator or a serialized engine worker so WSS waits do not block the cTrader main thread. Persist event/claim before broker execution; reconcile incomplete claim/result pairs on recovery. Do not replay a broker callback after an uncertain result.
2. Wire the real `NativeRecoveryBootstrap` into startup and restore, preserving older cohort finances and anniversary births. Current Robot startup does not pass the recovered context into `BrokerNativeEngine`.
3. Replace HTTP macro/news snapshots with WSS and preserve data availability timestamps. Historical reference macro/news inputs are archived, not proven point-in-time vintages. A neutral replacement changes results.
4. Run full repaired-freeze financial parity for 2023/2024/2026 on locked private historical inputs, including ledgers and floating equity. Synthetic passing groups do not establish this parity.
5. Resolve historical feed gap from 2026-10-09 cutoff to actual launch. Run authenticated Cloud account reconciliation and restart tests, then produce the final qualified `.algo`.

The private locked prices remain outside this source archive. Prior source checkpoint and original private runtime archives are preserved separately. Do not substitute an order probe or connectivity diagnostic for the final engine.
