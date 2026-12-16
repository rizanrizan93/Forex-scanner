# RIZAN — Prioritas pertumbuhan dari wallet USD 100

Tujuan riset adalah memaksimalkan pertumbuhan geometrik dari USD 100 dalam satu wallet aktual dan satu engine adaptif. Engine harus memilih strategi dari kondisi pasar, kesiapan eksekusi, biaya, dan kondisi wallet yang sudah diketahui pada saat keputusan. Tahun dipakai untuk membentuk jendela evaluasi. Shadow donor menjadi bukti pembanding, dengan jalur modal terpisah dari saldo aktual.

Pertahankan leverage 1:200 dan batas floating DD di bawah 60% serta margin maksimum 50%. Target riset tetap USD 1 juta untuk setiap jendela lima tahun penuh dan USD 10 miliar pada continuous replay. Compounding tetap terbuka di dalam batas risiko. Kualifikasi praproduksi tetap memerlukan native cTrader, uji kausalitas, Monte Carlo controller-in-loop dan DEMO prospektif.

## Bukti yang menentukan fokus berikutnya

- F4E tetap incumbent riset. F4B memulihkan start 2023 ke USD 30.826,99 dan USD 17.935,35. F4E mencapai USD 32.444,26 dan USD 27.317,77 untuk start 2024. F4E start 2025 berakhir di USD 88,26 dan USD 79,55.
- Growth-All standalone dari USD 100 mencapai USD 185,20 dan USD 150,17 pada pilot 2025, dengan DD 55,32% dan 53,93%. Pada 2024, Growth-All menghasilkan USD 290.681,14 dan USD 100.618,40, dengan DD 62,15% dan 63,55%. Pertahankan donor dan geometri native untuk pengujian yang terisolasi.
- Dari 16 hasil terminal F4S yang tercatat ketika prioritas ditetapkan, start 2019 mencapai USD 1.330.363,72 dan USD 187.390,03. Stress DD mencapai 65,57%. F4S berstatus diagnostik dan ditolak untuk promosi. F4T juga mengalami penurunan saldo pada kedua biaya dibanding G dalam pilot 2025.
- Bukti terminal berikutnya untuk F4S start 2020 memberi USD 749.247,60 dan USD 5.430.853,14, dengan DD 63,25% dan 65,34%. Perbedaan sizing pertama terlihat setelah lima order dengan identitas dan volume sama. Order EURUSD 9 Januari 2020 pukul 06:15:02 UTC memakai 6.000 unit pada 1× dan 4.000 pada 2×. Atribusi basket GUARD47 mencatat PnL USD 796.681,60 dan USD 5.231.310,72. Data ini menunjukkan divergensi lintasan dan kontribusi historis aktual, sementara penyebab seluruh selisih saldo masih memerlukan ablation terkontrol.
- Pertahankan anchor F3/CP136A untuk continuous compounding dan start 2019. Lindungi juga perbaikan F4E start 2024 dalam setiap uji kandidat small wallet.

## Urutan evaluasi

1. Telusuri intent yang benar-benar dapat dieksekusi dari USD 100 setelah biaya, minimum lot, kebutuhan margin, anggaran risiko dan state donor dihitung. Pakai donor yang sudah terverifikasi. Bandingkan pendapatan, sizing, dan opportunity yang hilang pada dua lintasan biaya dengan input yang terkunci.
2. Uji satu perubahan terisolasi pada state donor atau admission cold wallet. Kunci konfigurasi sebelum replay. Gunakan 2025 sebagai kasus pemulihan wallet kecil. Gunakan 2024 dan 2019 untuk menguji apakah perubahan mempertahankan pertumbuhan yang sudah terbukti, termasuk stress 2×.
3. Kandidat yang menunjukkan perbaikan saldo di dalam batas risiko masuk rolling start 2012–2026 dan continuous replay. Nilai start terlemah, median, ketahanan biaya, dan saldo continuous. Gunakan periode 2022–2026 sebagai jendela parsial dan pisahkan hasilnya dari target lima tahun penuh.

Catatan ini menetapkan prioritas evaluasi. Frozen V1 dan kontrak donor tetap dipertahankan. Bukti F4S tersimpan di [matriks terminal](F4S_MATRIX_RESULTS.json), [CSV saldo](F4S_ROLLING_BALANCES_2012_2026.csv), dan [audit lintasan biaya](F4S_COST_PATH_DIVERGENCE.json).
