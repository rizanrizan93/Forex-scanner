# F3 Medium read-only observer: immutable cutoffs and classifications
Reverified [job 156654347081](https://github.com/rizanrizan93/Forex-scanner/actions/runs/50765270782/job/156654347081) against observer source at 2aeb8751c20cc9f58c015dbb1006e160a861f1ed. One sample's timing tail (246104 at 09:01:56 UTC) exceeds its head (245128) by 976 sequence numbers. Quote coverage closes at 09:02 UTC and the funding totals sum to 243540 event/result rows. These are separate reads, not atomic evidence; neither cancellation nor this discrepancy demonstrates an engine fault or missed order.

Keep the existing routine monitor to one read-only job. Proposed acceptance contract for a future isolated observer: pin selected account/stream, active build proof and head in a short read-only snapshot, and use the same inclusive sequence bound for every journal-derived field. Only count closed minutes covered within the bound; lease/host data has separate observation times. Retain one verified historical funding baseline, then read only a capped `previous_head < sequence <= head` tail. If capped or there is an unexplained discontinuity, mark coverage incomplete; do not silently clear the interval. Track wall time and rows scanned. No change to production in this audit.

## Synthetic comparator classifier
Executed an in-memory eight-case fixture with head=8. Events: 1 eligible A, 2 claim A, 3 legitimate block B, 4 eligible C, 5 eligible D, 6 eligible E, 7 claim E, 8 reject E; concurrent append: 9 fill A, 10 claim C. Events 9–10 must not change this sample.
- A (complete, parity verified, decision deadline elapsed): claim pending.
- B (complete, parity verified, decision deadline elapsed): blocked.
- C (complete, parity verified, decision deadline elapsed): eligible, no claim.
- D ({"elapsed":false}): in flight.
- E (complete, parity verified, decision deadline elapsed): rejected.
- F (complete, parity verified, decision deadline elapsed): no signal.
- F ({"parity":false}): unknown.
- F ({"coverage":false}): unknown.

Classifier exercise only; not a SQLite implementation, a deployed observer change or a strategy replay. Actual classifier input requires matching strategy/quote/funding state with a validated network-disabled comparator and must separately reconcile broker history and closed orders. Until then the correct eligibility verdict remains unknown.