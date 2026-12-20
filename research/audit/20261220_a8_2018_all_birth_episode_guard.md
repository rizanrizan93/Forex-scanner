# Fresh native 2018 replay: all-birth incumbent guard

Ran the existing `--episode-protection` treatment in `qualify_medium.py`, freeze `f2878471425b6371b384c1f88ba43677a5a83a83`. Official CI runtime artifact 17273281118 (all manifest files checked), DLL `13742d58d81d56e677b0dc3c53190c12956f45571b735dfac9e0ef69cf5cfb48`. `--year 2018 --episode-protection --shadow-workers 4 --heap-mib 3072`, no warm/young wallets, dwell stays seven days. Pinned XAU/EUR/BTC inputs, actual cutoff 2022-12-30T21:58:00+00:00, 18 shadow wallets and two $100 main simulations. The runtime self-test verified profitable same-birth and older-cohort examples, rejection of non-prior evidence, and release after a realized loss.

| Fee | End balance | Floating DD | Margin | Sampled P95 | Switches | Guard rejections |
|---|---:|---:|---:|---:|---:|---:|
| 1× | $1440571.90 | 57.10% | 45.45% | 82.20% | 4 | 0 |
| 2× | $1110.19 | 56.91% | 41.27% | 86.32% | 9 | 0 |

Both fee arms matched the earlier same-birth switch signatures (timestamp, modes, pre-switch wallet and named cohort) and all four sampled-equity MC block summaries (NumPy 2.3.5, 4,000 paths per block). Compressed receipts are not claimed byte-identical. Neither fee arm triggered the guard in historical replay, so testing the guard on all births did not intercept the four stress-only transitions. This rejects the **specific profitable-episode guard** as an isolated 2018 repair; it does not disprove other criteria for switching.

Next compare a distinct dwell or two-observation confirmation treatment on locked starts, rather than repeating birth or profitable-episode gates. In baseline 2018 stress the November 28 → December 12 reversal spans 14 days, unlike the initial July → November switch. A longer dwell can discriminate the rapid reversal but not prevent initial entry into this episode; measure both fees and preserve the normal control. No broker, production, or controller-in-loop action.

New compressed main receipt digests: 1× `f8d0559fca28c4339b5af4180d5b2f6832f2e93ad8901aa810022aba47cf2831`; 2× `8fb515be1c8411be37a80a719bd381ecaee80a6f0f0c41412f77f580e6f5a2ed`.
