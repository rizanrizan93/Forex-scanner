# F3M106 minimum-volume screen vs actual replay path
Independent cross-check of F3M106_CANONICAL_MARGIN_SCREEN_20261220.json and F3M106_ROLLING_FUNDING_REPORT.json at c59ac0e1f4c0041333349e318ab5af266caeaaba. 2026 historical partial window through the Oct 9 cutoff; fixed-equity static BUY checks versus actual branch research replay, not Dec 21 broker prices or an engine eligibility replay. Percentage denominators are distinct per row.

| 2026 minimum-volume scenario | Sampled minutes | Max modeled margin USD | Under 50% after 2× entry costs at $50 | At $100 |
|---|---:|---:|---:|---:|
| EURUSD | 286325 | 6.04 | 100.00% | 100.00% |
| XAUUSD | 273491 | 27.97 | 84.22% | 100.00% |
| BTCUSD | 285899 | 19.58 | 100.00% | 100.00% |
| EURUSD+XAUUSD | 272462 | 33.96 | 0.00% | 100.00% |
| EURUSD+BTCUSD | 279940 | 25.40 | 95.98% | 100.00% |
| XAUUSD+BTCUSD | 269301 | 45.77 | 0.00% | 100.00% |
| EURUSD+XAUUSD+BTCUSD | 268299 | 51.76 | 0.00% | 98.75% |

The $50 historical 2026 wallet + $50 after a month closed 83 EUR + 11 XAU orders at 1× and 81 EUR + 11 XAU at 2×, no BTC orders, never more than one simultaneous symbol and zero recorded portfolio-budget blocks. Across 24 completed funding arms, 22 peaked at one simultaneous symbol and two at two. Portfolio-budget blocks are a specific receipt field, not all possible admission guards. The 0% static concurrent XAU pair pass rates do not establish that portfolio margin prevented historical entries; conversely, passing minimum-volume affordability does not prove native sizing, signal selection, quote or broker checks pass. Costs and leverage are modeled, equity in the path changes, and signal time denominators differ. No retroactive attribution of missing live orders, no production change.