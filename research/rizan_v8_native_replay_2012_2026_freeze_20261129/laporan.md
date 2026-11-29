# Replay C# RIZAN, 2012–2026

Pengujian memakai engine NovemberReplay V8, modal USD 100, satu dompet, tanpa reset, dan leverage forex 1:200. Engine menghitung transaksi dan equity dari candle M1 historis dengan jalur intrabar sintetis B. Rangkaian XAU/EUR memakai cache strategi inti mulai 2019 dan modul tambahan yang dibangkitkan engine. Varian bootstrap EUR memperpanjang sinyal pembuka fase awal ke 2012. Sumber R66 fase awal serta kernel R28 lengkap masih belum tersedia. Hasil ini berlaku untuk engine dan konfigurasi yang diuji.

| Kandidat | Biaya | Saldo akhir USD | Floating DD | Closed DD | Basket | Basket/bulan | Child fills |
|---|---:|---:|---:|---:|---:|---:|---:|
| V8_CONTROL_EXTENDED_2012 | 1× | 1,662,133,293.08 | 56.67% | 52.77% | 1,047 | 5.85 | 187,560 |
| V8_EUR_SEED_2012 | 1× | 1,083,600,564.63 | 61.15% | 56.64% | 1,079 | 6.03 | 119,455 |
| V8_EUR_SEED_2012 | 2× | 489,909,624.70 | 61.61% | 58.06% | 1,055 | 5.89 | 67,047 |

Kontrol memakai bootstrap dengan cache sinyal mulai 2019. Saldo USD 100 tidak dipakai untuk entry sepanjang 2012–2018. Kontrol ini mengukur efek mengganti bootstrap dengan sinyal yang dimulai pada 2012.

## Frekuensi dan perkembangan modal

Basket dihitung pada bulan entry WIB jika minimal satu order anak terisi. Dataset bulanan memasukkan bulan tanpa entry dan bulan terakhir yang parsial. Kolom child fills mengukur order yang sudah terisi dan tercatat dalam histori posisi.

| Kandidat | Biaya | 2012–2018/bulan | 2019–akhir/bulan | Bulan ≥15 | Bulan nol | Selisih ke target 15/bulan |
|---|---:|---:|---:|---:|---:|---:|
| V8_CONTROL_EXTENDED_2012 | 1× | 0.00 | 11.02 | 10/179 | 84 | 1,638 basket |
| V8_EUR_SEED_2012 | 1× | 1.01 | 10.46 | 10/179 | 35 | 1,606 basket |
| V8_EUR_SEED_2012 | 2× | 0.94 | 10.27 | 9/179 | 39 | 1,630 basket |

**V8_CONTROL_EXTENDED_2012 biaya 1×**. Saldo akhir 2018 USD 100.00. Handoff ke growth 2019-01-03 11:30 WIB dengan saldo USD 127.84. Saldo dan equity mencapai USD 1.000 pertama kali pada 2019-04-02 12:19 WIB. Margin puncak 54.07%. Cutoff 2026-11-13 10:00 WIB. Residual rekonsiliasi kas USD 0.000212.

**V8_EUR_SEED_2012 biaya 1×**. Saldo akhir 2018 USD 77.33. Handoff ke growth 2012-01-31 09:29 WIB dengan saldo USD 126.19. Saldo dan equity mencapai USD 1.000 pertama kali pada 2020-04-07 02:30 WIB. Margin puncak 53.12%. Cutoff 2026-11-13 10:00 WIB. Residual rekonsiliasi kas USD 0.000072.

**V8_EUR_SEED_2012 biaya 2×**. Saldo akhir 2018 USD 78.69. Handoff ke growth 2012-01-31 11:40 WIB dengan saldo USD 131.42. Saldo dan equity mencapai USD 1.000 pertama kali pada 2020-04-14 01:04 WIB. Margin puncak 52.29%. Cutoff 2026-11-13 10:00 WIB. Residual rekonsiliasi kas USD 0.000039.

## Monte Carlo equity

Setiap baris memakai 1.000 sampel ulang blok kalender dari equity per jam. Sampel mereplikasi perubahan equity di dalam hari, termasuk posisi terbuka. Floating DD historis berasal dari engine dengan sampling lebih rapat.

| Kandidat | Biaya | Blok | Median DD | DD ≥60% |
|---|---:|---:|---:|---:|
| V8_CONTROL_EXTENDED_2012 | 1× | 20 hari | 62.78% | 63.2% |
| V8_CONTROL_EXTENDED_2012 | 1× | 60 hari | 61.60% | 57.6% |
| V8_EUR_SEED_2012 | 1× | 20 hari | 64.73% | 72.0% |
| V8_EUR_SEED_2012 | 1× | 60 hari | 64.80% | 68.2% |
| V8_EUR_SEED_2012 | 2× | 20 hari | 69.03% | 85.0% |
| V8_EUR_SEED_2012 | 2× | 60 hari | 68.21% | 82.3% |

## Pembacaan atribusi rezim

Atribusi memakai H4 yang telah tutup saat basket dibuka dan memberi label pada hasil run. CSV atribusi merangkum PnL nominal serta return terhadap saldo referensi. Return itu membantu membandingkan kelompok yang dibuka pada skala saldo berbeda. Sampel kecil tetap perlu konfirmasi walk-forward. Lihat catatan peningkatan untuk rangkaian uji router, entry tambahan, dan kontrol risiko.
