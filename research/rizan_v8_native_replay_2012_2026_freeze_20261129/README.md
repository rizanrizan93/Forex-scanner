# RIZAN V8 Native Replay 2012–2026 Freeze 20261129

ID permanen: `RIZAN_V8_NATIVE_REPLAY_2012_2026_FREEZE_20261129`.

Tiga run C# NovemberReplay selesai memakai modal USD 100, satu dompet kontinu, leverage 1:200, dan jalur intrabar sintetis B dari candle M1. Cutoff 13 November 2026, 10.00 WIB. Status **riset, target gabungan belum lolos**.

| Run | Biaya | Saldo akhir USD | Floating DD | Basket terisi | Basket/bulan |
|---|---:|---:|---:|---:|---:|
| Kontrol V8 | 1× | 1.662.133.293,08 | 56,67% | 1.047 | 5,85 |
| V8 + bootstrap EUR 2012 | 1× | 1.083.600.564,63 | 61,15% | 1.079 | 6,03 |
| V8 + bootstrap EUR 2012 | 2× | 489.909.624,70 | 61,61% | 1.055 | 5,89 |

Kontrol memiliki nol basket pada 2012–2018. Varian bootstrap benar-benar mulai bertransaksi pada 2012. Bukti ini berlaku untuk konfigurasi V8 yang diuji. Source R66 Phase A dan R28 lengkap masih belum tersedia. Rencana router rezim dicatat sebagai hipotesis. Atribusi rezim mengelompokkan transaksi hasil replay berdasarkan data H4 yang tersedia saat entry.

- [Laporan replay](laporan.md)
- [Jumlah basket per bulan, WIB](basket_per_bulan.csv)
- [Hasil detail, termasuk annual dan Monte Carlo](hasil_replay.json)
- [Atribusi rezim](atribusi_rezim.csv)
- [Catatan peningkatan](catatan_peningkatan.md)
- [Identitas input dan runtime](provenance.json)
- [Integritas paket dan ringkasan setiap run](FREEZE_LOCK.json)

Direktori [receipts](receipts) memuat setiap basket dan audit ketiga run. Arsip JSON gzip penuh memuat order pecahan dan rekaman equity per jam. SHA-256 arsip penuh tercatat di audit setiap run.

Prompt untuk melanjutkan di percakapan lain:

> Buka repository publik rizanrizan93/Forex-scanner dan baca direktori research/rizan_v8_native_replay_2012_2026_freeze_20261129. Gunakan FREEZE_LOCK.json, laporan.md, dan catatan_peningkatan.md sebagai baseline RIZAN_V8_NATIVE_REPLAY_2012_2026_FREEZE_20261129 untuk riset native replay. Target saldo USD 10 miliar, floating DD <60%, dan rata-rata minimal 15 basket terisi per bulan.
