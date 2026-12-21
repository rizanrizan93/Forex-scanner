# A8 Medium 2018: neutral XAU admission
Independent native replay, compared with archived A8 7-day same-birth control. Input cutoff 2022-12-30T21:58:00+00:00, $100 single primary wallet per arm, 18 native shadow wallets and two terminal primary receipts; no live changes. Reproduce with frozen f2878471425b6371b384c1f88ba43677a5a83a83, runtime artifact 17273281118 and `qualify_medium.py --year 2018 --neutral-xau-admission --shadow-workers 4 --heap-mib 3072`. DLL `13742d58d81d56e677b0dc3c53190c12956f45571b735dfac9e0ef69cf5cfb48`. Original XAU `7a2d5c6fbee942caa7dcfab4eb84135317a8b90794dc6850f527c0113d6e135e`; derived XAU `9947d09147c921b7f76a94e843bd3598169623aec50777d8c110c834bf8f2ff8`. Original EUR/BTC unchanged. Parsed 2,826,092 XAU rows: 2,418,113 flag tuples changed; every non-flag field matched row-for-row. Only buy_ok/sell_ok were set to 1 on the native replay path; the canonical seed input remained unchanged.

| Cost | XAU admission | Ending USD | Floating DD | Margin | Baskets | Switches | Sampled P95 |
|---|---|---:|---:|---:|---:|---:|---:|
| 1× | archived | 1440571.90 | 57.10% | 45.45% | 678 | 4 | 82.20% |
| 1× | neutral | 13069.76 | 64.13% | 43.01% | 744 | 4 | 88.50% |
| 2× | archived | 1110.19 | 56.91% | 41.27% | 446 | 9 | 86.32% |
| 2× | neutral | 2365.70 | 64.68% | 43.66% | 697 | 4 | 89.90% |

At 2×, ending equity exceeds the frozen $2,162.76 reference but breaks the 60% floating-DD gate; 1× loses over 99% of archived ending balance. Both sampled-equity bootstrap P95s are above 60%; this is not a controller-in-loop MC. Both arms first diverge in the X-to-M switch, Feb 6 to Feb 7, 2019. At 2× the five later control switches no longer occur. The ablation changes both native admission and selector evidence; no individual trade or selector switch is proven the sole cause. Reject this full ablation as a promotion candidate, not all narrower causal XAU variants.

Terminal main receipt digests: `92886ff0e900294669c9d13dc0a388b9f4fc2e4b9211a42bef5565e45599130d` (1×), `36aa02d1b0de7d45f382790c087364e333fba14d8508e5e160bfe6007512a395` (2×). Private price and raw receipt data not uploaded.