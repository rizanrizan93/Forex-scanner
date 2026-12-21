# F3M108 prolonged open-wait visibility
Source: F3M108_CAUSAL_QUOTE_INGRESS.patch at 48482881ef76a58982aba3c98c55fc21a3f45873, QuoteIngressMetrics.OpenWait and NoteOpenWait. Source-derived predicate simulation, not a compiled cBot or broker reproduction. Assumes no prior rate-limited logs and other markets valid.

| Sequence in one logical minute | Checks | Distinct waits | F3M_OPEN_WAIT_QUOTE log times (ms) |
|---|---:|---:|---|
| same_quote | 5 | 1 | none |
| new_rejected_quote | 3 | 2 | 5000 |
| first_check_late | 1 | 1 | 5000 |
| recovers_before_threshold | 2 | 1 | none |

Exact sequences: same EUR quote A checked at 1, 4999, 5000, 16000 and 59000ms; A,A,B at 1,4999,5000ms; A first checked at 5000ms; A checked at 1 and 300ms then recovers. A and B are rejected snapshots (e.g. successive insufficiently fresh quotes). This evaluates the logging predicate only; it does not assert the engine remains in one minute under any actual feed pattern. The first observation before 5 seconds consumes the distinct transition; at 5 seconds the still-persistent quote no longer counts as changed, so the log is suppressed. Aggregate F3M_QUOTE_STATS wait counters still advance. For monitoring, reconcile matching complete minutes and journal Open/Gap/Claim/Result along with the counters; absence of F3M_OPEN_WAIT_QUOTE alone is not clearance. Zero claims do not establish that a valid strategy signal would have fired. The 20/20 earlier v1.0.7 coverage remains limited to its measured window and should not be treated as v1.0.8 data. No live changes.