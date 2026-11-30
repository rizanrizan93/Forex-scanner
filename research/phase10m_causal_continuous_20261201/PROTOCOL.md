# Causal continuous replay — protocol
Parent frozen commit cd63d959dbe658746cbb06316dfd1b95a3880e02. Research only.
- $100 initial, no deposit or reset, leverage 1:200, original single basket and volume caps.
- 2012–2026 available EURUSD/XAUUSD M1 archive through 2026-10-09, 2011 warmup. BTC stub loaded by runtime, not traded. Macro off.
- Universe: 2 symbols × 3 timeframes × 3 lookbacks × 2 sides × 4 entry families × 2 regime gates × 2 exits = 576 expert definitions. All raw candidates retained for shadow evaluation; no historical admission tape from 10512.
- Completed D1 regime, four categories; score computed with rolling global and regime-specific shadow outcomes. At timestamp t, release only outcomes whose closing minute+1 <= t. Closed-bar setup, entry at observed next M1 open. Stop-first approximation, cost-stressed shadow estimate.
- Fixed selector causal32: rolling 64 events, minimum 32 global and 4 same-regime samples, score=(sum(global)+sum(regime))/(n_global+n_regime+16)-1/sqrt(n_global+n_regime), admit best positive score >=0.15 at each timestamp; risk 2% if score<.45 else 3%. GuardStart .38, GuardFactor .20, EntrySizingBuffer .05, original margin guard. No date-based strategy switch.
- Independent regeneration on raw data truncated at 2019-01-01, compare decisions through 2018-12-30; final day excluded to avoid terminal shadow truncation.
- Replay with frozen native C# runtime, generated tape, B1 synthetic M1. This tests chronological scoring and execution, not a fully integrated live cBot or independent OOS. Do not treat historically frozen 10512/Maximum Growth decisions as causal.
- Source archive and actual receipts to be recorded separately when verified; no LIVE changes.
