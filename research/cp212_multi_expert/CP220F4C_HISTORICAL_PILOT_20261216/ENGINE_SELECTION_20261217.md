# RIZAN — pemilihan engine, 17 Desember 2026

F3 adalah acuan utama berdasarkan cakupan rolling dan kinerja pada jendela lima tahun yang telah terverifikasi. F4A+B adalah basis adaptif terbaik untuk kasus 2023–2024 yang memakai kontrak input sama. Status ini untuk penelitian. Seluruh kandidat masih menunggu kualifikasi LIVE.

Setiap start memakai USD 100 dan leverage 1:200. Start 2012–2021 memiliki lima tahun penuh. Start 2022–2026 berakhir di cutoff 9 Oktober 2026 20:59 UTC. F3 dan F4S memakai protokol historis masing-masing. Pilot adaptif 2023–2024 memakai physical price prefix, warmup, seed, dan cutoff yang sama.

## Sepuluh rolling lima tahun

| Ukuran | F3 | F4S |
|---|---:|---:|
| Median saldo normal | USD 335.887,48 | USD 17.252,39 |
| Median saldo stress 2× | USD 13.008,11 | USD 536,51 |
| Saldo terendah pada kedua biaya | USD 213,73 | USD 130,49 |
| Jendela lolos DD dan margin pada kedua biaya | 8/10 | 4/10 |
| Jendela mencapai USD 1 juta pada kedua biaya | 1/10 | 0/10 |

## Continuous 2012–2026

| Engine | Normal · DD | Stress 2× · DD |
|---|---:|---:|
| F3 | USD 2.730.925.883,61 · 54,51% | USD 2.256.008.259,18 · 58,58% |
| F4S | Belum terminal | USD 803.041.184,95 · 78,74% |

Hasil continuous F3 mereproduksi lintasan keuangan CP136A. Target USD 10 miliar tetap berlaku.

Drawdown maksimum continuous F4S stress mencapai titik terendah pada 30 Agustus 2016. Ekuitas kembali ke puncak sebelumnya pada 21 Oktober 2020. Saldo terminal stress sudah direkonsiliasi terhadap ledger basket dan order.

## Pilot adaptif 2023–2024

| Engine | Saldo terendah dari empat uji | Rata-rata geometrik saldo | Uji lolos DD dan margin |
|---|---:|---:|---:|
| F4A+B | USD 17.935,35 | USD 24.927,39 | 4/4 |
| F4E | USD 6.742,50 | USD 20.589,96 | 3/4 |
| F4U | USD 6.992,77 | USD 19.898,63 | 4/4 |

F4U 2024 mencapai USD 31.954,20 dan USD 24.953,64 dengan DD 53,84% dan 54,06%. Penurunan saldo pada kedua biaya untuk start 2023 memblokir promosi F4U. F4E 2023 biaya normal mengalami penurunan saldo dan DD 60,67%.

Pilot transfer F4A+B start 2025 menghasilkan USD 88,26 normal dan USD 79,55 stress 2×. Ledger, transaksi, kas, ekuitas, bulanan dan tahunan cocok dengan F3 pada kedua biaya. Bukti kurang pada 11 dari 437 evaluasi dan cohort tambahan tidak menghasilkan perpindahan. Basket saat mode X aktif mengalami kerugian terbesar pada kedua biaya. Pemulihan akun kecil 2025 tetap terbuka.

Matriks F4S mencatat 31/32 hasil terminal. Sebanyak 29 receipt mentah diperiksa ulang. Dua saldo normal awal 2012 dan 2013 dipertahankan dari checkpoint GitHub ber-hash.

Target kualifikasi tetap USD 1 juta pada setiap lima tahun penuh, DD di bawah 60%, margin maksimum 50%, uji kausalitas, Monte Carlo controller-in-loop, dan DEMO prospektif sebelum LIVE.

[Saldo rolling lengkap](ROLLING_BALANCE_COMPARISON_2012_2026.csv) · [Audit dan angka presisi](ADJACENT_START_AUDIT_2023_2024.json) · [Bukti F4A+B start 2025](AB_2025_COLD_WALLET_TERMINAL.json) · [Matriks F4S](F4S_MATRIX_RESULTS.json) · [Inventaris arsip privat](NATIVE_EVIDENCE_STORAGE_20261217.md)

[Status continuous normal setelah kegagalan executor](F4S_CONTINUOUS_NORMAL_STATUS_20261217.md).
