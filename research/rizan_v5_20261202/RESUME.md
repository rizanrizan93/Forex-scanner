# RIZAN AUTONOMOUS ADAPTIVE ENGINE V5 — resumable checkpoint

Research branch: `research/rizan-v5-autonomous-20261202`. Frozen V4 and R3 remain untouched.
Parent research: `405c3ea934ece76858ef9127446ba1b0a4ccfa19`.

## Completed, independently reproducible
- CP00 project lock: `ec350c641e33b29fae82f6e151e6e3cdfd1bd5b4`
- CP01 C# risk governor fixtures: `8b87681abde31b5de7eef41ba205c773e019f368`.
- CP02 observed historical concurrency audit: `6c93db3de2850d8e4b40399e5b7658bdcc65998e`.
- CP03 C# capacity planner fixtures: `c939ccb66b798ccc0ff8cd5f07aea7f8ce20870b`.
- Reproduce both C# suites from the branch using:
  `dotnet run --project research/rizan_v5_20261202/RizanV5RiskTests.csproj -c Release`
  Latest successful CI run 46829928459, job 143284165225.
- 50,000 randomized risk fixtures, 20,000 capacity fixtures, 240,818 assertions across the two logged suites on latest run. No native V5 financial replay yet.

## Input provenance
Previous archive: RIZAN_ADAPTIVE_BEAR_P0_P4_CONTINUATION_20261202.zip
SHA256 edb67e3f354748537cb80959c09cb27aac742ab25f67cdac40bcb81928eb3d96.
Private market CSVs are excluded; use the previous four source archives and
the restoration scripts in research/adaptive_bear_integration_20261202.
Verify the canonical input and tape hashes against CP05/CP06; do not substitute new data.
Original replay runtime is pinned separately; compile a NEW isolated build for V5.
Use `capacity_audit.py <previous archive> <output json>` to reproduce historical diagnostic.

## Next work — P0/P1 integration gate
1. Create one order authority in the replay host, with all current positions,
   pending orders, and in-flight reservations counted atomically. Do not block
   protective closes or risk reduction. Reconcile IDs and reservations before
   releasing any risk, especially after unknown submit outcome.
2. Connect the risk core to the capacity planner. Avoid double application of
   the drawdown multiplier. Normalize sizes then independently validate exact
   total risk, margin, volume, and child count before submission.
3. Obtain broker-specific specifications and confirm account type, symbol units,
   FX conversion, tier calculation and stop-out. Use explicitly labelled
   conservative hypothetical specs until verified. No live calls/trades.
4. Consolidate only exact equivalent contracts, with per-child virtual ledger,
   partial close, queue/ACK and protection semantics. Do not assume compatible
   contracts preserve realized prices under changed execution.
5. Compile native replay overlay. Fresh off-mode full B1/B2 parity must be
   demonstrated against original archived reference before active tests.
6. Run paired 2012–2026-11-13, $100 continuous shared wallet, 200x leverage
   nominal upper limit, zero deposits. Measure actual floating DD, margin,
   orders, maximum concurrent positions, stopout, baskets per all calendar months,
   ledger, execution faults and terminal cash. Compare risk-only, capacity-only,
   and joint cases. Carry no future information into strategy choice.
7. Fixed-basket diagnostic, native replay and sampled-equity MC are distinct;
   market-path stress and independent OOS required. No risk or profit promotion
   solely from fixtures or historical curve rescaling.
8. Continue P2–P10 from PROJECT_LOCK.json after the engineering gates pass.

## Known limitations
Only isolated decision/planning components are validated. Existing snapshot
restore has no external durable storage or complete broker order state.
The planner's tier estimator is a modelling assumption and the exhaustive
oracle uses the same estimator; not independent broker margin verification.
Real ticks, stopout, latency, actual FP Markets capacity, production execution,
retrospective Phase A, full adaptive selection and out-of-sample remain open.
The 10-position rule is a research cap, not a stated FP Markets broker cap.
No ongoing job required. No main, LIVE, VPS or frozen branch changes.
