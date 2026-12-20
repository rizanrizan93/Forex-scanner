# Fresh A8 Warm Recovery replay: start 2018

Ran the frozen historical `qualify_medium.py` from `f2878471425b6371b384c1f88ba43677a5a83a83` with the official CI runtime artifact 17273281118 (all manifest files verified). Executed its published self-contained apphost using the same CLI arguments. Core flags: `--year 2018 --cohort-births --warm-start-recovery --shadow-workers 3 --heap-mib 3072`. Verified full canonical inputs, pinned rolling XAU/EUR/BTC price locks, and actual cutoff 2022-12-30 21:58 UTC. The BTC continuous source was recovered byte-exact by appending the missing 20:59 UTC October 9 bar from the archived raw prefix, then checking the frozen full-file digest. No broker or production contact.

| Fee | Ending balance | Frozen Medium | Floating DD | Margin | Sampled equity P95 | Baskets/month |
|---|---:|---:|---:|---:|---:|---:|
| 1× | $1440571.90 | $1440571.90 | 57.10% | 45.45% | 82.20% | 11.31 |
| 2× | $1110.19 | $2162.76 | 56.91% | 41.27% | 86.32% | 7.44 |

The run completed 42 shadow arms and two $100 main arms. Both reproduced the earlier same-birth balances, risk metrics, sampled P95 and exact switch sequence by time, from/to, pre-switch balance and named cohort. The compressed receipt digests are different; no byte parity is claimed. Neither cost made an older or younger cohort switch; the four stress fallback switches still selected the same-birth Y2018_C500. This is a verified non-activation control for Warm Recovery, not a new success of its mechanism. Stress remains 48.67% below frozen Medium. Reject using this warm policy alone as the 2018 fix. Next test the same-birth fallback selection separately with paired fee and untouched normal control; do not tune the archived results in place.

Runtime SHA-256: `13742d58d81d56e677b0dc3c53190c12956f45571b735dfac9e0ef69cf5cfb48`. Warm main receipts: 1× `40a6edd35a8fadef8da259db5768bc3319d6fb159e5bde5e81d8e1d23dfcb1c3`; 2× `123a8d22f859c8430f4ee6ea97ab1094b692fdba8e0304cee0694bd88d570998`. Sampled equity uses NumPy 2.3.5, 4,000 paths per 12/24/48/96 block; controller-in-loop P95 is unmeasured.