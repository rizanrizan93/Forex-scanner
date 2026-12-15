# RIZAN CP220F3 Final — 15 Desember 2026

Checkpoint penelitian native C# untuk satu wallet XAUUSD, EURUSD, dan BTCUSD. Modal awal $100 per run, leverage 1:200, path B. Biaya 1× adalah skenario normal dan 2× adalah skenario stress. Cutoff data adalah 9 Oktober 2026 pukul 20.59 UTC.

## Mulai dari checkpoint ini

Rolling 15/15 dan continuous 2012–2026 sudah selesai. Gunakan hasil dan hash dari [audit](CP220F3_ROLLING_CONTINUATION_AUDIT.json), [CSV rolling](CP220F3_ROLLING_PROGRESS_V3.csv), dan [hasil native continuous](EXT_2012_RESULTS.json). Rujukan runtime, konfigurasi, serta hash arsip ada di [manifest](CHECKPOINT_MANIFEST.json). Percobaan baru dapat memakai hasil di sini sebagai pembanding.

- Repo ini memuat arsip ringkas yang dapat dibaca GitHub dan ChatGPT. ZIP kerja lengkap bernama `RIZAN_CP220F3_CONTINUATION_20261215.zip` dengan SHA-256 `c4f37f66d47a2952775f9c03c1104fb16d1be20e2f4ff90093d84c11ba61af69`. Arsip kerja berisi file runtime terverifikasi dan receipt granular.
- Parent `676e64911b07c46813301768983cf922c130f196` memuat petunjuk kelanjutan sebelum rolling dan continuous dituntaskan. F3 memakai build `a7730f33f5aec3cbfc59bca2ba3dda5925eca194`.
- Fokus lanjutan adalah membedakan keputusan growth yang benar-benar mengubah transaksi dan meningkatkan cakupan pembanding pada saldo sebanding. [Diagnosis biaya start 2016](CP220F3_2016_COST_PATH_DIAGNOSIS.json) menguraikan jalur saldo setelah pergantian mode.

## Continuous 2012–2026

| Biaya | Saldo akhir | Floating DD | Margin maksimum | Perpindahan mode |
|---|---:|---:|---:|---:|
| 1× | $2.730.925.883,61 | 54,51% | 45,67% | 1 |
| 2× | $2.256.008.259,18 | 58,58% | 43,48% | 1 |

Kedua skenario F3 mencatat satu perpindahan I → M setelah bootstrap. Saldo akhir, kurva ekuitas, order ledger, cash ledger, dan hasil bulanan serta tahunan sama dengan CP136A standalone pada tiap skenario biaya. Pada jalur ini, I dan M menggunakan aturan growth yang sama setelah growth aktif. Target saldo continuous $10 miliar belum tercapai. Monte Carlo ditangguhkan sebagai prioritas riset. Hasil ini berstatus replay historis.

## Rolling start 2012–2026

| Jendela | Saldo akhir normal | Saldo akhir biaya 2× | Floating DD normal / 2× |
|---|---:|---:|---:|
| 2012–2016 | $479.055,40 | $264.065,87 | 36,44% / 38,42% |
| 2013–2017 | $35.743,72 | $213,73 | 42,95% / 45,41% |
| 2014–2018 | $7.885,54 | $2.597,67 | 45,84% / 47,43% |
| 2015–2019 | $1.626,17 | $492,71 | 52,46% / 53,43% |
| 2016–2020 | $123.646,11 | $6.205,53 | 58,09% / 57,45% |
| 2017–2021 | $192.719,55 | $29.787,33 | 57,12% / 58,09% |
| 2018–2022 | $1.440.571,90 | $2.162,76 | 57,10% / 55,15% |
| 2019–2023 | $12.917.543,65 | $1.755.322,18 | 57,95% / 59,81% |
| 2020–2024 | $808.584,40 | $120.134,85 | 63,22% / 64,88% |
| 2021–2025 | $3.678.305,48 | $19.810,70 | 62,68% / 57,69% |
| 2022–2026* | $16.714.917,65 | $1.255.258,92 | 62,49% / 63,80% |
| 2023–2026* | $509,47 | $259,09 | 51,82% / 52,46% |
| 2024–2026* | $19.543,86 | $15.101,12 | 55,91% / 55,38% |
| 2025–2026* | $88,26 | $79,55 | 51,42% / 52,88% |
| 2026–2026* | $293,58 | $287,29 | 44,84% / 45,41% |

\* Start 2022–2026 memiliki data parsial sampai cutoff. Start 2012–2021 memiliki jendela lima tahun penuh.

Empat belas dari 15 start untung pada kedua biaya. Dari 10 jendela penuh, start 2019 mencapai $1 juta pada kedua biaya. Start 2020, 2021, dan 2022 melewati batas floating DD <60%. Margin maksimum di seluruh rolling adalah 45,97%. Dua receipt referensi normal I dan X dipakai kembali setelah pemeriksaan catatan terminal dan rekonsiliasi ledger. Referensi M biaya normal mereproduksi 141 catatan bulanan dari batch sebelumnya.
