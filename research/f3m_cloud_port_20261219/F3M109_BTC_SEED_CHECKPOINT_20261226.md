# RC1 checkpoint foundation — native BTC and seed adapters (26 Dec 2026)

Verified run [51900689766](https://github.com/rizanrizan93/Forex-scanner/actions/runs/51900689766), job 160463195418, commit e5c71c96c7db13f92272b0bae80a680543840501. 24/24 newly added assertions passed at 1x and 2x fees; native port tests and cTrader SDK compile passed. All callbacks were virtual, disconnected; no real broker/VPS activity.

- BTC: synthetic $2,000,000 initial balance deliberately forces a native batch. One request at cut, two requests after suffix, one open position after suffix, two settled positions following expiry. Exact exported virtual wallet and BTC controller states versus uninterrupted run. Wrong profile and connected restore rejected.
- Seed: synthetic $500; one protected virtual position at cut, recovery adds no duplicate settlement callback, one settlement, identical suffix and state. Native owner-approved frozen settings unchanged; tests do not evaluate historical returns.

The adapters are not wired into actual cBot startup. Observed-latency fills and live primary callbacks remain outside scope. Neither actual $50 account sizing nor real order or Cloud restart is verified. No deployable release is qualified. Next: integrate typed Simulation state, actual shadow evidence and selector, independently certified journal checkpoint/tail, live receipt reconciliation and scale/restart qualification.
