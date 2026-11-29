# Agenda peningkatan RIZAN

## Saldo awal dan frekuensi

1. Bekukan baseline dan uji varian dengan satu perubahan per percobaan. Bandingkan saldo pada akhir 2018, waktu mencapai $125, $250, dan $1.000, jumlah basket, serta floating DD. Ini menunjukkan apakah variasi entry mempercepat bootstrap atau hanya memperbaiki hasil setelah modal besar.
2. Bangun ulang cache sinyal inti XAU dan EUR secara kausal mulai 2012. Jalankan varian isolasi yang hanya mengganti cache. Ukur kontribusinya sebelum membuka jam atau menaikkan risiko. Bandingkan dengan baseline yang sengaja memakai cache strategi inti mulai 2019.
3. Uji tiga keluarga entry secara terpisah. EUR M15/H1 breakout dan pullback mengikuti tren. XAU M15/H1 sweep dan reclaim untuk range serta kompresi yang pecah untuk trend. BTC H1/H4 kompresi dan continuation setelah 2019. Setup harus menunggu candle sumber tutup, memenuhi spread dan ukuran lot minimum, serta memakai aturan entry, stop dan expiry yang sama di kedua jalur harga.
4. Hitung target 15 sebagai basket yang memperoleh setidaknya satu fill. Catat tingkat bulan di bawah 15, persentil ke-10 dan selisih entry dari target. Log penolakan per tahap mulai dari kandidat, filter rezim dan sesi, batas margin, hingga broker simulasi. Pisahkan kekurangan sinyal dari kekurangan kapasitas untuk mengisi order.

## Pemilihan strategi berdasarkan rezim

1. Gunakan candle H4 yang telah tutup untuk membaca tren naik atau turun, range, transisi, dan shock. Gunakan spread EMA20–EMA80 relatif harga dan volatilitas, slope EMA, serta dua konfirmasi untuk perpindahan normal. Shock dapat berlaku segera. Router repo sudah punya sebagian rule dan perlu run C# terpisah untuk menguji manfaatnya terhadap baseline.
2. Dalam mode shadow, evaluasi breakout, pullback, dan sweep termasuk kandidat yang tidak lolos router. Simpan rezim dan versi aturan saat entry. Evaluasi per satuan risiko setelah spread, slippage, dan biaya. Tambahkan penalti ketidakpastian untuk sampel kecil. Jika bukti lintas biaya kurang, pakai baseline atau kurangi ukuran pada rezim berisiko.
3. Seleksi walk-forward dari hasil yang sudah settle. Uji rolling 24–36 bulan, pilih modul untuk kuartal berikutnya, dan pertahankan holdout terakhir. Terapkan ambang pergantian dan masa minimum antar pergantian. Pertahankan cara mengelola basket yang sudah terbuka sampai exit.
4. Ukur jumlah switch, saldo dan DD setelah switch, persentase waktu setiap rezim, PnL bersih per R, fill rate, dan berapa entry berkualitas yang diblokir. Bentuk hipotesis dari tabel atribusi replay, lalu uji di jendela berikutnya.

## Floating DD dan pertumbuhan akhir

1. Ukur floating DD dari equity mark to market yang digunakan engine. Pada runtime kandidat, uji throttle dari high-water mark equity, risiko terbuka lintas simbol, dan batas margin. Ambang uji yang masuk akal adalah pengurangan risiko bertahap sekitar DD 25–40%, dengan pemulihan ukuran setelah equity pulih. Pilih kurva yang menjaga pertumbuhan setelah biaya.
2. Uji lebih dulu re-entry setelah struktur baru terbentuk dan sesi tambahan dengan expectancy positif. Catat basket yang berkorelasi agar sinyal berbeda tidak menggandakan eksposur USD. Ukur incremental PnL terhadap baseline dengan jadwal biaya dan margin yang sama.
3. Setelah mencapai target frekuensi, cari kandidat yang meningkatkan saldo sambil menjaga floating DD di bawah 60% pada jalur intrabar A dan B, biaya normal dan ganda. Untuk stress, tambah fill di M1 berikutnya, spread, pendanaan dan batas volume yang sesuai tier. Uji ukuran order dengan margin dan stop-out yang sesuai model broker sebelum menafsirkan angka saldo sebagai kapasitas eksekusi.
4. Jalankan Monte Carlo blok 20 dan 60 hari dari equity replay dan laporkan persentase jalur yang melampaui DD 60%. Monte Carlo statistik memeriksa ketahanan urutan hasil. Uji replay ulang yang mengacak delay dan spread diperlukan untuk menilai dampak eksekusi pada sinyal dan sizing.

## Temuan yang memandu prioritas

- Pada biaya 2×, tahun 2012–2018 hanya menghasilkan 79 basket. Periode 2019 sampai cutoff menghasilkan 976 basket, rata-rata 10,27 per bulan. Target frekuensi membutuhkan perbaikan pada kedua fase. Penambahan 4,73 basket bersih per bulan hanya menutup kekurangan fase akhir.
- Pada biaya 2× sejak 2019, XAU menghasilkan 200 basket di rezim uptrend dengan profit factor yang dinormalisasi terhadap saldo referensi sebesar 2,23. Di range, 126 basket memberi 1,19. Uji entry tambahan XAU searah tren sebagai prioritas, lalu periksa apakah PnL tambahan tetap positif setelah risiko basket yang tumpang tindih.
- EUR di range sejak 2019 menghasilkan 60 basket dengan profit factor ternormalisasi 0,85 pada biaya 2×. Uji sweep dan reclaim sebagai pengganti modul inti di range. Gunakan calon arah tren atau transisi sebagai pembanding. EUR tetap perlu diuji sebagai mesin bootstrap karena hasilnya bergantung pada fase modal dan rezim.
- Meta data saldo referensi BTC belum konsisten tersedia untuk membandingkan kualitas per rezim. Tambahkan equity, risiko awal, spread, dan margin saat entry untuk semua simbol. Ini memungkinkan laporan net R yang setara.
- Nilai rata-rata setelah entry tidak cukup untuk menentukan router. Ukur kesempatan yang tidak diambil dan evaluasi perubahan di data berikutnya. PnL nominal besar di tahun akhir dapat mendominasi statistik gabungan.

- XAU menyumbang sekitar 97% PnL portofolio pada biaya 1× dan 98% pada 2×. Kesenjangan ini memprioritaskan diversifikasi entry EUR/BTC dengan korelasi PnL rendah. Kenaikan ukuran XAU saja memperbesar konsentrasi.
- Modul inti mulai aktif dari cache 2019, walau input harga XAU dan EUR tersedia sebelum itu. Gunakan perbandingan cache lama dengan cache dibangun dari 2012 untuk memisahkan kekurangan cakupan sinyal dari kelemahan strategi di rezim lama.
- Tiga kejadian penolakan basket penuh pada biaya 2× berbeda dari 1.130 blok anggaran portofolio. Tambahkan ID kandidat yang stabil agar log dapat membedakan satu kesempatan entry dari beberapa percobaan atau child order yang diblokir.
