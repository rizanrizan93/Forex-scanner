# Reversible regime research checkpoint — 2026-11-30

Status: **RESEARCH ONLY / NO NEW FINANCIAL NATIVE REPLAY / NOT PROMOTED**.

The previous full-period B1 benchmark remains PROFIT_7941_D1_756_H5000_G20_BTC128, ending USD 2,332,607,769.595777 with modeled floating DD 58.84409477973691%. This is not a robust four-path result or broker capacity proof. The historic cutoff is 2026-11-13 03:00 UTC. No change to main or LIVE.

## Executed diagnostics
- Input: archived_monthly_returns.json from research/causal-regime-router-diagnostics-20261130, blob ad35f58e2b071f4e70f5d6c11370a4e89adfddc7; 8,409 underlying archived baskets. This input does not contain a complete monthly 7941 stream.
- 7,776 policy configurations in phase A (B1/B2) and 7,776 in phase B (B1 only). Same cross-cost weights in phase A, 0.1% modeled one-way turnover fee. Training-only parameter selection.
- Phase A selected model ends 3,008.40 / 1,569.02 USD, closed monthly DD 40.92% / 33.06%. Test 2016–2018 growth 26.97% / 83.80%. Exact truncated-prefix decisions. 3,000 paired block resamples, 6,000 scenario paths. These are normalized sleeve return diagnostics, not independent order replay; underlying module pool reused.
- Phase B: 0/7,776 satisfy 40% monthly closed-DD training gate. Sensitivity 50% cap is explicitly diagnostic, not a promoted result.
- See ROUTER_SCREEN_ACTUAL.json and reversible_router_screen.cjs.

## Actual policy build
ReversibleRegimeRouter.cs is a pure isolated C# policy. 19 policy tests passed on Actions run 46347428957. Additional streaming D1 detector and tests are on the separate draft PR #929 branch research/reversible-regime-router-ci-20261130, commit b67cd7579124c6aae6f50b00c82241043ab8b704; check the corresponding run for detector result. The build uses no broker data, does not deploy, and is not a historical financial replay.

## Integration contract (not yet implemented)
1. Preserve existing incumbent order management and settlement independent of router entry admission. Never clear a pending queue, reset the shared wallet, reset equity peak, or force-close merely to change strategy. Only hand over ownership when all positions/queues/settlement are flat and healthy; block new entries while draining.
2. Feed daily market snapshots based on completed, available D1 bars, separately per asset. Feed BOTH cost scenario shadow outcomes with unique identifiers, actual close timestamp, and publication timestamp. Implement time-efficient buffers and checkpoints, no retrospective winners. The current detector is a single-asset prototype; H4, macro vintage, and live shadow execution are not yet integrated.
3. Score shadow outcomes over rolling windows with sample floors, shrinkage and downside penalty. Validate comparability of risk-normalized returns, frequency and opportunity cost before cross-sleeve ranking. No score from a future close, unfinished bar, missing data, or revised historical macro value.
4. Apply risk scale before volume normalization to existing risk/margin caps, keep all post-fill protection checks. The soft 25% DD and hard 55% entry-pause thresholds are provisional. Entry pause is not liquidation, and cannot guarantee DD <60% during gaps. Hard pause remains latched for review.
5. Preserve legacy behavior for router-off. Test neutral parity by exact full receipt and ledger before changing financial behavior. Test all transitions and cash conservation, including queued BTC and addon positions.
6. Use verified original M1 inputs. Run 7941 A1/A2/B1/B2 as controls, then reversible challenger four paths with costs 1x/2x and explicit spread/delay stress. Compare 2012–2015, 2016–2018, 2019–2022, 2023–cutoff; year splits diagnostic only, no date-based strategy switches. Report ledger, annual equity DD, monthly basket counts, time to capital milestones, capacity, and Monte Carlo. Perform nested walk-forward and prefix tests. Historical pool reuse prevents claiming independent future robustness.
7. For 2016–2018, target incremental log growth vs 7941 under four scenarios. Add or remove BUY/SELL modules only after controlled ablation and validate in expanding windows. Use inactive shadow sleeves to detect recovery; don't assume permanent bearish/bullish regimes. No mandatory frequency threshold, per latest mandate.

## Current blocker
All attempted local container/Python execution calls failed with ClientError. No new native financial replay or parameter calibration of the new detector has been executed. Do not infer a higher balance from the unit tests or monthly proxy. Resume from the previously archived original data/runtime checkpoint once local execution is available.
