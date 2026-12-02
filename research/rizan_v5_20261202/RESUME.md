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


## CP05–CP10 continuation (latest)
- CP05 authority compiled: e4196b9b8c56e1b15ce737671eaf7b7b8b2fc7af; 29 assertions and 128 simultaneous contenders, one reservation.
- CP06 native runtime: 5c97d9127f379debc8cde615b9443bcf296d8d96; artifact 15580861295 SHA256 52ccdf2adde0799b93fb57767e0ab76b94005d8963e3ad6835037ef2d8fd76e2.
- CP07 exact canonical inputs: 1a4b639ae28667b5ceeaa151b728d404176ed06b.
- CP08 six actual native pilot receipts: 4feccda7c505a28b82b72b5cc15bb7c69428ecab. Physically truncated Jan–Jun 2012 XAU/EUR, BTC helper nonoverlap. Exact off-mode parity both costs. Active reject-only $107.62/$109.99, DD 9.22/5.27%, 14/12 baskets. Control $232.31/$176.55, DD 26.53/26.24%, 106/97 baskets. No full history result.
- CP09 MC: bc7082d7f446cc21929d354a9ea4b7a1fc7f03ee; 64,000 sampled-equity paths, sparse active sample, no promotion.
- CP10 evidence index: 94d42cc7f768cf3e1207d69f22ab79a9f8abba40. Download ZIP RIZAN_V5_CP09_NATIVE_PILOT_20261202.zip, SHA256 e11a868ca1b59272e711771c265b649379ba0920d3991e8fbf8bd5e4d05189a9. Contains both pinned runtimes, six raw receipts, configs, scripts and exact pilot manifests; private feed data excluded. Full input attempt timed out; no jobs remain.

### Resume HERE (supersedes earlier immediate next steps)
Implement seed-aware sizing before submission with a risk-budget envelope, min-volume affordability and exact absolute protection/risk/fee recomputation. No double scaling; independent post-normalization and post-fill checks; maintain off parity. Do not silently change fixed growth child contracts. Test both costs on predeclared longer separate windows, then growth consolidated virtual subledger and 10-position capacity pilot. Obtain broker specs, full 2012–2026 control/risk-only/capacity-only/joint and MC. No promotion from small bounded sample. P0/P1 remain incomplete; keep P2–P10 roadmap and frozen incumbents untouched.
