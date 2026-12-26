# F3M v1.0.9 certified historical input release — 2026-12-26

## Evidence and scope
- User screenshot on 24 December: journal_restore_events managed memory 150.6 MB then 158.5 MB; instance startup follows at 11:48:16.904 UTC. Screenshot does not establish the process exit cause or OOM.
- VPS observation 26 December: bridge active, no service restart recorded since 22 December, NRestarts=0. No VPS/cBot mutation, no orders.
- Exact pinned RC1 source SHA256: bf3dd5a7a1aeea582fdaa123467223da6f420ee08df809ab4f93cf13c0298121. Includes the isolated restart diagnostics and gap cursor repair. The rejected reflection optimization is not included.

## Concrete source finding and repair
NativeBootstrapFactory and the recovered fixed donor wallets share Data objects that retain all immutable historical packed M1 prices long after financial replay completes. These historical inputs are not required for observed broker quotes once fixed wallets are promoted and streaming seed/daily state is installed. Release only these raw price arrays, after checking complete recovery, exact certified boundary, fully consumed physical daily input, fixed donor wallet status, and exact Data identity. If verification cannot establish eligibility, release is skipped. No financial history, indicator cache, seed ledger, selector evidence, current quote, primary BTC readiness data or position state is reset. No forced GC added to production. Release is executed after engine creation and observed latency installation on both initialization and journal restore.

## Native synthetic tests (CI)
Run: https://github.com/rizanrizan93/Forex-scanner/actions/runs/51883856978
Commit: a291960d795f2cf1cfba08e8f92897a823fc8ce4
Artifact: F3M109_HISTORY_RELEASE_NATIVE_TEST_ONLY, ID 17887181340.
- Native port groups: 39/39 PASS; both .NET builds succeeded.
- 315,648 synthetic historical rows, 24 recovered shadow wallets and one primary wallet. 6,098,706 bytes of compressed input logically released.
- Forced collection test: 3/3 original packed input objects rooted on retained baseline; 0/3 rooted after candidate release.
- Managed heap immediately before/after forced collection in candidate: 15,615,736 -> 8,957,728 bytes (~42.64% reduction). Retained baseline: 14,839,808 bytes. These measurements are synthetic and neither Cloud RSS nor production savings.
- All 25 financial fingerprints identical before release and after 120 observed synthetic minutes/360 ticks; mode identical. Guard verified no release before Supply, Replay or Complete; repeat is no-op.
- Initial run 51883664289 demonstrated fiscal parity but an inconclusive heap measurement; superseded by stronger weak-reference and collection gate.

## Qualification boundary
Not a live deployment or proof of eliminated Cloud restarts. No actual production journal or actual broker Cloud test in this run. The existing journal has a verified old gap-cursor defect; fix does not retroactively invent missing minutes. Shadow price-parity audit remains separate. Replay still reads the full journal prefix, so runtime can increase with journal length. Production release requires isolated actual-journal restoration, exact receipt and ledger reconciliation, resource-limit test, and a controlled demo restart/soak before any real deployment. Do not reset or rewrite the live journal to conceal missing evidence. No guarantee of no future restarts. 
