# RIZAN Phase A million-factorial search (research-only)

Parent: b786bd42b75ad9bd07bb15fb7e49582ebafd9b70.
Goal: phase 2012–2018, $100 initial continuous shared wallet, 1:200 leverage, nominal per-basket cap 4%, observed open risk <5%, margin <50%, floating DD <60%, target $10m. No change to old native position capacity. No LIVE deployment.

Research groups:
* 10100: distinct four risk/exit choices per 10 existing modules (4^10). Two scenario calibration, all four + chronological folds + reused diagnostics on shortlisted configurations.
* 10200: 4^10 alternatives; module 1 choices disjoint by risk/outcome vector from 10100. Full B-path retrospective diagnostic on calibration-eligible codes; no independent OOS.
* 10300: new cross-instrument relative momentum and EMA reclaim/sweep, completed XAU and EUR bars aligned exactly. Only past returns and volatility used at signal time; filter by observed opening price. Physical prefix check at 2016. Synthetic four-path outcomes, no live execution.
* 10400: two new active cross-asset modules, distinct 3% and 4% risk choices, nine original modules with four alternatives, one original module fixed. 4^9 * 2^2 = 1,048,576 unique encoded configurations.

The accompanying private archive contains executable scripts, configuration arrays, frozen profiles, tapes and native receipts. Check audit status before interpreting any results. Raw price CSVs are excluded; use the previously hash-verified Phase A inputs. Exact freeze artifacts are reconstructed from previous checkpoint and new source, not inferred from ending balances.

Reproduction order from prior checkpoints:
1. phase10m_factorial10100.py
2. phase10m_factorial10200.py
3. phase10m_newalpha10300.py
4. phase10m_crosscombo10400.py
5. run_factorial10100.py <candidate ids> (two concurrent native jobs; A/B x 1/2)
6. Audit only completed receipts with phase10m_audit.py.
7. Confirm SHA-256 of all artifacts against archive manifest.

Prior incumbent policy selection is retrospective; even training-ranked candidates inherit this selection. Native M1 synthetic paths are not real broker ticks. Monte Carlo sampled equity marks are not fresh native price paths. Do not treat historical results as expected live returns. No existing VPS, cBot V0.2, or Frozen V1 changes.
