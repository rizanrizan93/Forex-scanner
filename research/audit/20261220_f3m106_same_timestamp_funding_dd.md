# F3M106: same-timestamp deposit receipt and adjusted drawdown

Source `a5e60b405cb1cad3612db656ffdcfc505dc76a00`, `F3M106_FUNDING_LIFECYCLE.patch`. The SDK build succeeded, but the funding class allows equal observation timestamps and invalidates delayed adjustment only when `flow.At < lastObservation`. Independently executed an arithmetic fixture transcribed from those predicates; this did not run the compiled cBot or assert that FP Markets actually emits this ordering.

Start with $50 equity, fall to $40, then deposit $50 (equity $90, no intervening trading return):

| Observation sequence | Source-derived adjusted maximum DD |
|---|---:|
| Receipt arrives with first $90 mark | 20.00% |
| $90 mark arrives without receipt, then receipt arrives on a second observation with the exact same timestamp | 55.56% |
| $90 mark at a timestamp strictly after the funding receipt timestamp, then delayed receipt is handled | unavailable |

The equal-timestamp case first marks an unadjusted NAV peak of 1.8. The later receipt updates units but cannot unwind that peak, and the strict comparison does not mark it unknown. This finding concerns the **reported adjusted drawdown**, not verified trading outcomes or proof a real deposit was mishandled. Add an explicit integration fixture for same-time asynchronous receipts and faithfully distinguish simultaneous receipt versus two observations with equal timestamp. A conservative repair is to invalidate adjustment when a prior accepted mark may already include that flow, unless the marked sequence can be reconstructed. Do not use adjusted DD as certified on broker funding until this and real receipt ordering are tested. No VPS, broker, account settings or order changes.