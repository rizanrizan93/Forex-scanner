# F3 Medium — P0 recovery incident, 26 Dec 2026

**Status: candidate only; original Cloud termination cause and restart repair remain unverified. No live release, deployment, broker action, bridge mutation, journal reset or production branch change.**

## Evidence
- Exact RC1 source artifact 17514803916 / source ZIP SHA256 bf3dd5a7a1aeea582fdaa123467223da6f420ee08df809ab4f93cf13c0298121 verified locally. Source identifies build 1.0.9-rc1.
- User reported repeated autonomous startup and journal_restore_events progress approximately 745,182 events; managed heap roughly 123.7–149.2 MB. These metrics do not prove OOM or a specific Cloud kill reason.
- Restore consumes the full prefix from sequence zero, regenerates signals, replays native shadow wallets, then applies every Event and reconciles its receipts. The previous bulk candidate improved transport but did not eliminate full replay. Existing CPU qualification (run 51011698377) passed exact synthetic parity but failed material speed gate; not live-qualified.
- Source has no explicit Stop() in journal_restore_events; explicit controlled broker-tail preload stop and OnStart failure are separate. Worker Fault() pauses new orders; platform termination details are still missing.
- BrokerNativeEngine.Mode starts I. Primary enables CP220F growth selector. Cp220GrowthSelector.Mode also starts I; actual change requires paired evidence and repeated confirmation while idle; seven-day dwell after a switch. M is selected autonomously or reconstructed when journal events are replayed, not a manually fixed donor. Actual user instance's donor-change reason/time not yet established.
- Separate P0 remains: shadow/broker quote validity parity. Do not change financial rules during lifecycle diagnostic; no missed live order has been established.

## Candidate patch
Applies to exact pinned source archive. Adds cooperative cancellation and rate-limited lease heartbeat in the outer restore loop (including Header/Warm/Bootstrap records), monotonic cumulative restore timing, counted progress, explicit observed vs replayed donor-transition telemetry, and best-effort OnStop telemetry. It does not skip events, change claims/results, alter strategy or order permission, or claim root cause. Verified clean dry-run and exact patch application locally; native SDK build and isolated port regression passed; see qualification below. A log with no F3M_STOP is not conclusive evidence of kill because abrupt termination can suppress callbacks. The patch is not a fix for the O(N) replay.

## Required exit gates
1. Obtain complete cTrader journal around restart, including any F3M_FAULT, stopping/killed message, previous Ready, latest restored event and last observed time. Correlate with Cloud termination reason/resource limits and bridge lease/read-only observations.
2. Native compile and standard isolated port regression; no execution credentials or release artifacts. Test interruption during bootstrap, restore and catch-up, and exact prefix/receipt/funding/24-wallet fingerprints.
3. Implement durable, versioned checkpoint at a complete and reconciled event boundary: serialize full causal signal/selector/wallet/funding state and logical clock; bind to account/stream, source version, history and verified journal prefix; atomic publish; fallback to prior validated prefix if interrupted. Never skip receipts or reset historical state. Verify identical replay and continuation, cost scenarios, peak RSS/throughput under representative Cloud constraints.
4. Demonstrate repeated restart recovery to READY with advancing journal on isolated demo/read-only environment. Only then consider replacement with explicit owner decision. 

## Qualification receipt
- Run [51879628190](https://github.com/rizanrizan93/Forex-scanner/actions/runs/51879628190) completed SUCCESS; job 160395711850; pinned commit 36010b083a8eb2907601725d0289634e9965db44.
- Artifact 17884818633, digest sha256:3f76f0998e492b7f1da38e9f1e63436a3d60728fe882eb037a867647afcf0ee4. PORT_TEST_RESULTS.json inspected: 38 named synthetic integration suites all PASS. SDK compile completed. liveBrokerTested=false, historicalFinancialParity=false. New diagnostic hooks themselves have not been exercised on actual Cloud recovery; no release .algo published.
