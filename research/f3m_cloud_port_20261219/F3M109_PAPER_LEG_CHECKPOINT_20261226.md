# RC1 disconnected paper-leg checkpoint qualification — 26 December 2026
Baseline: pinned RC1 source SHA256 bf3dd5a7a1aeea582fdaa123467223da6f420ee08df809ab4f93cf13c0298121. Candidate commit 7f9e30ae5ce0e825f1046989454e7a1e94885092. GitHub Actions run 51899848620, job 160460535517: SUCCESS. SDK build and isolated native port suite succeeded; 41 paper-leg assertions passed.

The test uses synthetic signals and disconnected virtual accounts, one leg at a time, and $5,000 virtual initial balance for the fixture only. It cuts after preparing a native basket and before a simulated bridge ACK. Native pending intent, simulated transport cursor, wallet and tracked basket restore exactly. No real account, real broker callback, journal update, deployment or financial receipt is accessed.

| Leg | Simulated cost | Requests before/after ACK | Open / closed immediately after ACK | Native + virtual wallet suffix |
|---|---|---|---|---|
| EURUSD | Normal | 0 / 1 | 1 / 0 | Exact |
| EURUSD | 2x | 0 / 1 | 0 / 1 | Exact; BATCH_BUDGET_REJECTED_CLOSED |
| XAUUSD | Normal | 0 / 1 | 1 / 0 | Exact |
| XAUUSD | 2x | 0 / 1 | 1 / 0 | Exact |

Preceding runs 51899510187 and 51899694059 failed respectively because the EUR stress fixture assumed a position must remain open and because XAU pre-refresh detached basket timestamps used noncanonical default DateTime encoding. The final fixture compares actual outcome and exact native/virtual state; detached basket now uses the native UTC converter. It rejects missing ACK, wrong symbol and a broker-connected host. No frozen strategy decision or risk guard was changed.

Not production-qualified. These are explicit research-only paper-leg adapters, not integrated into the cBot live startup. Still need full Simulation and remaining native controller snapshot, real broker receipt reconciliation, independently verified journal prefix/lease-fenced atomic sidecar and representative-scale restore performance and Cloud qualification. No guarantee of uninterrupted Cloud runtime; no RC or algo promoted. No new live observations. No changes to VPS, deployment, Order=No default, financial journal or transactions.
