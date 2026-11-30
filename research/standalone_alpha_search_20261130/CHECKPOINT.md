# Standalone alpha research checkpoint — 2026-11-30

**Status: no candidate promoted; no engine or LIVE modification.**

- Actual static grid: 1,048,576 distinct fixed risk-scale configurations, 2,097,152 cost-scenario evaluations, 5,021 archived baskets, training 2012–2015 and locked validation 2016–2018. This is a settlement proxy, not a fresh native market replay. Executed result: `STATIC_ALLOCATION_EXECUTED_SUMMARY.json`, workflow 46358268585 job 141647347125.
- Training winner: B1 $1,794.99, B2 $1,463.31; continuous end-2018 $1,657.64 and $1,405.15; closed DD 41.146% and 39.027%. Test growth factors 0.92348185 and 0.96025541. Rejected for negative validation growth. 6,000 realized-return bootstrap paths; DD>=60% 4.8–16.3%. Prefix audit and fixed-module cash parity passed.
- New public H1 signal screen is prepared in `fetch_public_h1.py` and `standalone_alpha_screen.py`; first run 46357723490 failed downloading Dukascopy data (HTTP 503). Retry 46358268585 standalone job was in progress at checkpoint. No completed new-price result verified.
- Private replay runtime remains inaccessible; do not substitute simulated prices or claim native order testing. Existing 7941 B1 benchmark $2.333B / 58.84% floating DD is unchanged; target >$10B remains unmet and robust four-path validation remains incomplete.

Next: recover verified original M1 archives, generate new BUY/SELL signal families without integration, select candidates using training-only criteria, validate with nested walk-forward, all four execution paths and native floating drawdown, Monte Carlo, and capacity/friction stress. Promote only on actual incremental evidence; future profit cannot be guaranteed.
