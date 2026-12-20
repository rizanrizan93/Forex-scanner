# F3M107 cross-symbol minute-open gate (source-derived)

Source: F3M107_QUOTE_GUARD.patch at 7214bd552106f654d731972dab4e82f4a580ba90, BrokerQuoteAdmission.Check and the changed minute-open loop around lines 482–493. Reproduced the branch predicate in a ten-case truth table, not compiled Robot execution. At second 30 assume XAU and BTC market open and both quotes fresh. Evaluate the whole minute-open call, not an individual tick.
 
| EUR quote | EUR market open | This call can proceed | EUR check |
|---|---|---|---|
| fresh | true | true | None |
| fresh | false | true | None |
| exact_15s | true | true | None |
| exact_15s | false | true | None |
| over_15s | true | false | StaleTimestamp |
| over_15s | false | true | StaleTimestamp |
| future_1ms | true | false | FutureTimestamp |
| future_1ms | false | true | FutureTimestamp |
| crossed | true | false | CrossedQuote |
| crossed | false | true | CrossedQuote |

A skipped incoming bad tick no longer takes the old fatal INVALID_BROKER_QUOTE path. Separately, during minute open, a bad latest quote on any market marked open results in return before processing that attempted combined snapshot, even when other quotes are usable. A closed EUR market is omitted. This combined early return existed for timing checks in v1.0.6; v1.0.7 also applies finite, positive and non-crossed checks there. This is not proof that a valid later snapshot is missed or that any observed journal Gap came from EURUSD. Verify with a Robot-level timed fixture (bad EUR followed by fresh EUR in the same minute, then persistent bad through minute rollover), measuring Open/Gap and shadow and primary chronology. Do not remove the gate or use replacement quotes without separately validating coherent portfolio snapshots.

Funding scope: v1.0.7 patch does not modify FundingLifecycle.Observe. An observed initial zero-to-positive funding receipt shows first funding ingestion only; it does not establish correctness for a subsequent deposit at the same observation timestamp. The 24/60 completed historical arms are v1.0.6 research harness results, not v1.0.7 quote-feed or broker parity.