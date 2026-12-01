# RIZAN_AIE_V1_CAUSAL_PILOT_20261201
RESEARCH ONLY; FAILED PROMOTION. Parent 63456965891ce6b27c4c131ae38954750e8c5b30; preserve 8962 and 10512 immutable benchmarks. No main, LIVE, cBot or VPS edits.
## Actual executed tests
Three private original archive SHA256 hashes matched 10512 freeze lock. XAU/EUR historical M1 end 2026-10-09, BTC 2026-10-15; common replay cutoff Oct 9. Python 3.13/numpy 2.3.5/pandas 2.2.3/numba. 20 arms per asset (60 total); prior closed OHLC bar features, online shadow returns updated after decision/close; one asset per interval, continuous $100 wallet, no deposits. Assumed round-trip costs XAU 5bps EUR 2bps BTC 12bps. OHLC adverse excursion DD proxy, not broker equity DD; no lot/margin/stop-out engine. Selection on 2012–2018, reporting through 2026-10-09; historical data already researched, not independent OOS.
| Case | Configs | 2018 cash | End cash | DD proxy | Trades/month | 20d MC DD>=60 | 60d MC DD>=60 |
|---|---:|---:|---:|---:|---:|---:|---:|
| H4 | 109 | 59.26875 | 44.95797 | 55.0573% | 32.339 | 23.5% | 23.8% |
| D1 | 241 | 83.82136 | 89.33608 | 42.6192% | 18.971 | 12.1% | 15.8% |
Both 4/4 selector prefix checks pass on prepared arrays, not whole pipeline proof. H4 effective exposure 1x, D1 0.5x, not native 8962 leverage sizing. H4 drawdown lock halted new entries from 2021. H4/D1 2x cost cash 48.53115/78.14140; 3x 57.76019/78.98454; 5x 100/76.95433 (H4 zero trades). 2000 realized-daily-return bootstrap paths per 20/60-day case, not floating DD simulation.
## Archived receipt allocation diagnostic
Nine distinct full 2012–2018 B1/B2 native monthly histories from RIZAN_BULL_BEAR_COMPOUNDING_CHECKPOINT_20261130.zip. Duplicate return stream removed. 288 configurations selected on 2012–2015 max worst B1/B2 ending cash under 35% cash DD; top 3 by trailing 3-month log return minus 0.25 std, equal weight, fully allocated, no positive gate. 2016–2018 subsequent reporting. B1 cash 3871.96254, monthly cash DD 34.5403%, 4000-path 3-month-block MC DD>=60 5.325%; B2 2674.01988, DD 33.0070%, MC 4.25%. Equal-weight control 4037.17720/2390.40133. B1 router underperforms equal weighting, B2 outperforms; both underperform strongest retrospective single profile ROBUST_7522. Survivorship and retrospective candidate selection, correlated arms, and nonportable return scaling prevent interpreting results as actual shared-wallet replay. No new native C# execution or floating DD certification. Total 638 tested configurations across three experiments.
## Reproducible local checkpoint
ZIP RIZAN_AIE_V1_CAUSAL_PILOT_20261201.zip, 43637 bytes, SHA256 b9ce9bf29400cc5540dfcb8f54c093c02da376b224c64a2061deb4c881ff4c08, ZIP integrity PASS. Contains actual source, input SHA256, all configuration results and instructions; raw private price data excluded. ZIP delivered separately, not uploaded to GitHub.
```
40af7ff2a5cc182d7b279b9c5fe3d432122604e7d9da349944275bc376ef6c30  prepare.py
ce03e3da0f39ebe804382de544ad5fe0182b5270e19ee3ea46258b81638d44a1  receipt_router.py
aaf1dd461946d17b476c881100b7eb097b5ec78d1f7eb8411940f1d5091f6153  research.py
ff975bb834f29e621af2a7912710edff7ad823fd39515cce11bb4d1a1d2dfb  research_daily.py
8da5fdcfe164569bb82154cbc90726e563c324b0ae063048e051b18594c7e021  results.json
a0b9571cf5b43c79efc2f64844c9abf18e90ff01a8b2ba36832ccfea385cbc1a  results_daily.json
005ebe5854782bd11d114e54f86a845e8cd17ea990a99191dc5433364b84fa8c  results_receipt_router.json
```
## Next native gate
Restore original 8962 runtime and source strategy generators, remove retrospective admissions/calendar splice, instrument event-time strategy IDs and shadow outcomes, compare causal selector vs fixed core and equal-weight baselines. Complete B1/B2/A1/A2 native 2012–Nov 2026 with continuous $100, 1:200, floating DD <60%, >=15 baskets/month, verify broker lot/margin/capacity and real ticks; independently test unseen regimes. This session has no .NET/C# runtime and raw data through Oct only. $10B target unmet. No live deployment or future return claim.
