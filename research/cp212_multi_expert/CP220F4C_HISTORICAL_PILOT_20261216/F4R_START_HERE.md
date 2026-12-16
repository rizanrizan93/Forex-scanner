# CP220F4R — capital efficiency checkpoint, 2026-12-16

Completed in regular ChatGPT, no Work dependency. Protected F4E remains incumbent. Prior checkpoint F4O 6683063ebb28240b94a6ad2bb8af62c61a15dcb5.

## Actual native results
Twelve new terminal receipts (three builds, two disabled controls and two active arms each) using locked 2025 G standalone $100, 200 leverage, 1x/2x costs, cutoff 2026-10-09T20:59Z. Exact disabled financial parity for all three runtimes against original G, including order/basket/cash/equity/monthly/annual, DD and margin. Zero contributions/terminal errors. All ledger and receipt hashes reverified.
| Candidate | Normal | Stress | DD normal/stress |
|---|---:|---:|---:|
| Original G | 185.19733979243614 | 150.16575305695244 | 55.3232/53.9329 |
| F4P grid repair | 185.19733979243614 | 150.16575305695244 | 55.3232/53.9329 |
| F4Q stage carry | 154.08395824811046 | 149.02162147800533 | 53.5749/54.1037 |
| F4R independent margin | 169.65062400295338 | 131.8682267411655 | 60.1912/60.9645 |

F4P technical audit useful; grid repair has no observed effect (0 repair events at $100), not promoted. F4Q and F4R rejected for paired growth regression, F4R also breaches DD60. No change to donor G, F4E, production or live account. No full rolling, continuous or broker validation in this session.

## Actual binding constraint evidence
F4P shared cap zero attempts XAU 175/159, EUR 37/37, BTC 17/18. XAU normal 154 both risk/margin, 15 risk-only, 6 margin-only. EUR normal 31 margin-only, 4 both, 2 risk-only. XAU normal 165/175 equity=free margin (absence of margin exposure proxy, not proof of no pending reservation). Median XAU normal risk need 16.740 vs budget 5.645; margin 21.233 vs budget 13.603. Stress median risk 14.872 vs 4.679. Many attempts at effective risk floor ~3% equity, dynamic margin ~7.2% equity because original SharedMarginBudget couples nominal margin to shared risk budget. Counts not unique opportunities or foregone PnL. F4R admits more orders but both costs lose growth and breach DD. Preserve original dynamic margin. F4Q first 14 orders match original, then extra EUR stage-1 order Feb 24 2025; total compounding path changes. Avoid causal attribution of whole regression to that one trade.

## Reproducibility
F4P build 49782195615, artifact 16990997204, DLL 7a84f4317e23f260a9c897185f5b45eec57965a301d780f631955264a0880dfe; 10000 grid boundary fixture pairs, 78 selector fixtures. F4Q build 49782677662, artifact 16991582084, DLL 617bc1017899ec93302995ed65bf1af93151ae9b1861219d47514c9bc72c7b2d; 7 stage fixtures. F4R build 49783195843, artifact 16991027960, DLL 68e994bf9d42e2cb76b6c78b3aaae136a1e974d8e383600b6947a3b285bc398c. Code, preregistration and terminal summaries in repo; raw 12 accepted receipts, logs, executed runners and summary in chat ZIP RIZAN_CP220F4P_F4R_NATIVE_RESULTS_20261216.zip (2712562 bytes, SHA256 48004fa319de1fb922db2d2f683053a52a2d45d4bd0261bdea11d7881089b34f). ZIP not uploaded to GitHub or Drive. Reuse previous private archives and locked input root. No ongoing process.

## Next development: feasible recovery donor intelligence (not implemented)
Do not stack additional margin loosening, stage carry or switching thresholds. Current issue is a minimum economically feasible trade under depressed risk budget, not an absent margin ceiling. Preserve original shared risk and margin envelopes. Restore separate native donor geometries already present in the library, especially lower capital recovery/seed and EURUSD strategies, plus tighter structural-stop variants only if independently supported. Evaluate at the true $100 wallet and at comparable shadow cohorts. For each signal, record completed-bar availability, symbol/side, exact minimum volume, stop distance, all-in cost, risk and margin, and reason for each rejected feasible/unfeasible candidate. Treat native donor alternatives as distinct strategies; no hindsight stop shortening, fractional broker volume, synthetic balance scaling or extra cash. Select only among feasible causal candidates with paired-cost native evidence. First exact standalone equivalence, then unified wallet ablation, positive 2024 and holdout starts, full 2012–2026 rolling and continuous, MC and real-broker qualification. F4P/Q/R start 2024 and unified variants not tested. Targets remain $1M every completed five-year start and $10B continuous, not forecasts or promises.
