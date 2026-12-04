# CP07 Capital Productivity — execution protocol
Parent CP06 terminal 6be0210696a06a37fa4723de43f981d548d05638. Research only. Preserve main, Frozen V1/V4/R3, live, VPS, bridge.
All replays use actual recovered canonical M1 inputs, $100 continuous wallet, leverage 200, cost 1x/2x, path B, cutoff 2026-11-13T03:00:00Z. V5 authority, seed cap .06, portfolio stress .10, entry margin .40, static symbol cap .08, CP06 headroom active. No new broker positions.
Experiment definitions (early 1x outcomes already known when this document was committed; remaining runs not yet terminal):
1. Early equity handoff $1000 or $2500 (D1 off), exact CP06 FAMILY_RISK, original one-way lifecycle.
2. Idle fallback: $2500 threshold, D1 off, same 2012–2018 seed tape, extend seven existing extra formulas into 2019–2026 with original CP06 matured-shadow selector, seed guard .25/factor .5. Seed fallback can enter only flat with no active XAU/EUR leg, BTC queue, or pending order. This is sequential idle allocation, not concurrent seed/growth. Existing NoForeignExposure stays active.
3. Profit retention: same fallback arm; initial risk distance recorded after protection. Tighten stop at observed 1.5R/3R/5R to .35R/1.5R/3R, respectively. No widening, no future marks.
Gate all final results: floating DD<60%, MC P95<60% at both costs, margin<=50%, >=15 baskets/month, terminal balance >=$10B. No promotion without independent OOS and broker capacity validation. Native source prefix, financial prefix and market-path stress are separate validations.
Observed canonical BTC data starts 2019-01-01; do not claim pre-2019 BTC trades.
