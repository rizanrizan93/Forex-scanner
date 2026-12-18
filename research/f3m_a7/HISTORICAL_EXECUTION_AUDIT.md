# A7 historical financial execution

Base commit `c00bec955f89608122d95d6d16ccbe0f730fe7d8`. CP205C source ZIP 16684711102 from run 49133708353 matched its GitHub digest `99f6a0848136d990bd1cecad89a32430b9ef123589968d34cdb84e1da7f3c4e8` and every member in its SHA-256 manifest. Applied all nine Medium patches in the original workflow order, then A2 through A6D. Independently verified A6D run 50179198766 runtime ZIP and 187 member checksums, including DLL `ebfba970301439948df94feff518d2e4f104f75211602bd2d5630b30a2d3e5f6`. Verified the A6D CI evidence ZIP digest separately.

## Execution and dependencies

| Area | Frozen source and behavior | Status after this change |
| --- | --- | --- |
| Lifecycle | `native_replay/Replay.cs` merges XAU, EUR and BTC rows, skips idle minutes to the next eligible tape timestamp, advances synthetic quotes, then forces terminal settlement | `Initialize`, `AdvanceMarket` and `FinalizeReplay` own the financial state. The historical driver owns the merge, idle seek and physical prior XAU row. |
| Host and wallet | `source/PortfolioHost.cs` creates the three native engines. `native_replay/ApiStubs.cs` owns the simulated account, marks, fills, commissions, margin and positions. | The existing implementations execute inside each `Simulation`; no new broker route. |
| Orders and baskets | `PrepareBasket`, `ProcessQueue`, `ManagePositions`, synthetic ACK delay, `Record`, `RecordBtc` and seed/add-on settlement | Same ordering, fill model and settlement calculations. Invalid frames are rejected before mutation and execution faults invalidate the lifecycle. |
| Risk and margin | `ReplaySizing.cs`, `EarlyRiskPolicy.cs`, `PortfolioHost.cs` and the host's pending risk, margin and free-margin checks | Existing policy and simulated checks apply. The 2026 fixtures use the protected 40% entry-margin setting and 1:200 baseline. Actual broker margin authority is still required for A9. |
| XAU growth | `Data.XauTape`, `source/xau/FrozenCore.cs`, `CompressionEntry`, `ResearchXau.Generate` and `ResearchShadowRouter` | Still generated in batch. Preserve complete-bar confirmations and precedence where timestamp collisions occur. The added swing generators contain legacy 2018 history and 2019 eligibility bounds. |
| EUR growth | `Data.EurTape`, `source/eur/FrozenCore.cs`, `EurFeatures`, `EurSignal` and `VirtualStep` | Still generated in batch. Preserve previous physical-row virtual outcomes and fast/slow update order. |
| BTC growth | `BtcCore.Signals`, `EntryFamilies.MergeBtc`, `ResearchBtc.Attach` and `ResearchBtc.Compression` | Still generated in batch. Preserve availability, collision precedence, spread and session behavior. The optional legacy compression generator has a 2019 eligibility bound. |
| Growth-family shadow router | `ResearchShadowRouter` scans future historical rows to settle individual trials, then filters eligible evidence with strict `Closed < at` | Replace the batch settlement scans with an incremental pending book under prefix and future-perturbation tests before claiming causal feed equivalence. |
| Seed and CAAE | `SeedController` reads the two frozen-format seed inputs and `CaaeShadowSelector` reads the daily market file in the control path | Feed-driven A6D and A4 implementations are available but donor execution still reads files. Historic wait/fill uses preloaded OHLC and is not a live tick path. |

The adapter preserves the archived per-arm sparse clock. Feeding all market minutes into a wallet and evaluating the selector on all of them may change its decision schedule, equity curve and terminal marks. Any dense feed change requires its own parity evidence. The live candidate also needs a prospective definition of growth-family availability that does not use an absolute calendar date to choose strategies.

## Qualification

[A7_HISTORICAL_FINANCIAL_PARITY.json](A7_HISTORICAL_FINANCIAL_PARITY.json) records six fresh isolated donor controls. The comparison covers actual market history from the January 2026 start through the input cutoff on October 9, 2026, with the frozen warm-up from January 2023. Both binaries were built with .NET SDK 8.0.419. The six receipts were byte-identical to the fresh A6D control receipts, with 23 exported fields per receipt and exact protected endpoints. Fifteen historical/synthetic regression commands also produced identical normalized output. One pre-existing variable-timing line was normalized.

To reproduce, run the workflow's source reconstruction and build steps. Recover and verify the private price data using `research/f3m_a4/restore_continuous_inputs.py` and recover the original seed bytes using the already-qualified A6D driver in `research/f3m_a6c/qualify_integrated.py`. Run `qualify_historical_lifecycle.py --help` for local binary and input parameters. Store private prices and native receipts outside Git. The JSON report contains hashes and public research metrics only.

This checkpoint qualifies isolated historical financial execution. It does not qualify full streaming growth signals, A6D seed or A4 regime integration, a unified candidate balance, the 30 rolling arms, continuous Medium, broker DEMO or live deployment.
