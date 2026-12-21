# A8 Medium native 2018 selector dwell diagnostic
Paired archived 7-day A8 control and fresh 21-day native test through 2022-12-30T21:58:00+00:00. Same $100 wallet, same birth cohort, no warm recovery or episode protection, 18 shadow + 2 primary terminal receipts. No LIVE activity. Reproduce from frozen f2878471425b6371b384c1f88ba43677a5a83a83 using `qualify_medium.py --year 2018 --dwell-days 21 --shadow-workers 4 --heap-mib 3072` with the verified artifact 17273281118. DLL: `13742d58d81d56e677b0dc3c53190c12956f45571b735dfac9e0ef69cf5cfb48`; pinned price hashes: `{"xau.csv":"7a2d5c6fbee942caa7dcfab4eb84135317a8b90794dc6850f527c0113d6e135e","eur.csv":"c6c446912d0ce245f15a16ff285eab92917690630164d4417aa29ef9cdeb1647","btc.csv":"d59189b42ebef50755b2788d970e7d373bde6c737ec6def53eba8d96b0072da6"}`.

| Cost | Dwell | Ending USD | Floating DD | Margin | Baskets | Switches | Sampled-equity P95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1× | 7 | 1440571.90 | 57.10% | 45.45% | 678 | 4 | 82.20% |
| 1× | 21 | 1440571.90 | 57.10% | 45.45% | 678 | 4 | 82.20% |
| 2× | 7 | 1110.19 | 56.91% | 41.27% | 446 | 9 | 86.32% |
| 2× | 21 | 1238.32 | 57.91% | 41.27% | 445 | 7 | 84.48% |

The 1× switch trace and summary metrics were unchanged. In 2× the first divergence is the return from I to X, December 12 to December 20, 2019; the two January/February 2020 switches no longer occur. This is a policy sensitivity, not attribution of profit to a single individual switch. Stress improves by $128.13 but remains 42.74% below the $2,162.76 frozen reference and floating DD rises 1.00 percentage point. Both P95 values exceed 60%; the sampled P95 does not rerun the controller. Stress activity remains 7.42 baskets/month. Do not promote.

Terminal primary receipt SHA256: `9ae3c5d5a52bb7e25f86952de1aba531e61120fba5f2becdd65fef9a1a94602e` (1×), `76873f128030e3929a16403b80e52b6964c1b02b0c28a6ba8ea705adfd13b2f7` (2×). Raw receipts and price data not published.