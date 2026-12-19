# A9 broker shadow: asynchronous frame compatibility

Source `433527c27bcafd2d53e14f9f6f4449348be11477`: `research/f3m_a9/native_wallet/Simulation.BrokerWallet.cs`, `F3mBrokerWalletQuote.cs`, `F3mBrokerShadowPortfolio.cs`. This is a source-derived predicate test executed on synthetic timestamps in milliseconds relative to the UTC minute, not a compiled native replay, real feed test, or edit to the bridge.

The first observed EUR quote occurs at 100 ms. The first XAU quote occurs at 400 ms, so this two-symbol frame is first available to the coordinator at 420 ms. The wallet sets the last accepted tick to the maximum first quote timestamp (400). A second valid EUR tick can already have arrived at 210 with event time 200, before the frame was available; direct post-open delivery is rejected, even if its original receipt time is replaced by 420 (which also loses clock provenance).

| Case | Event ms | Receive ms | Clock ms | Last tick ms | Predicate result |
|---|---:|---:|---:|---:|---|
| buffered same-minute EUR quote | 200 | 210 | 420 | 400 | clock reject |
| same quote replayed at frame availability | 200 | 420 | 420 | 400 | clock reject |
| new EUR quote after frame starts | 450 | 460 | 420 | 400 | accepted |
| event-time out of order on otherwise valid feed | 430 | 500 | 490 | 470 | clock reject |
| exact next-minute receive | 59500 | 60000 | 420 | 400 | clock reject |
| future quote | 460 | 450 | 420 | 400 | quote reject |

Reproducer for the tested guards (valid positive bid/ask and all dates UTC):
```js
const classify = (at, observed, clock, last) =>
  observed < clock || observed >= 60000 || at < last
    ? "clock reject"
    : at > observed ? "quote reject" : "accepted";
```

The strict stop is appropriate for uncertified inputs. It is **not a defect in the published EUR-only synthetic fixture**, which does not claim multi-symbol transport. The integration must specify the price available for a new decision at the common observation time versus price events needed for managing already-open virtual positions before that boundary. Do not blindly backdate decisions or discard earlier received quotes: the latter can erase an intraminute virtual stop. Minimum acceptance fixture: opposite arrival orders; a third symbol starting later; prior open position whose stop crosses before the common opening; and late delivery over the next minute without changing earlier decisions. Run with fixed inputs at both costs before claiming broker event parity. This audit did not contact the VPS or broker and did not modify a cBot.