# F3 dikunci sebagai baseline — 17 Desember 2026

Baseline F3 ditetapkan pada [commit beku 8dd14e536db599d34422854508d26553f61523db](https://github.com/rizanrizan93/Forex-scanner/commit/8dd14e536db599d34422854508d26553f61523db), juga ditunjuk oleh branch `freeze/rizan-cp220f3-final-20261215`. [Identitas dan checksum](F3_INCUMBENT_LOCK_20261217.json) mengunci laporan rolling, manifest dan runtime Linux C# F3. Eksperimen berjalan di branch riset. Kualifikasi LIVE belum selesai.

F3 memulai dari I dan memilih otomatis di antara I (CP136A), X (CP200-style), dan M (M5). Selector memakai mark portofolio native dari tanggal sebelumnya saja, horizon pertumbuhan 14/28/84 hari, pembanding biaya 1× dan 2×, kesebandingan modal, drawdown, dua konfirmasi dan jeda minimum tujuh hari sesudah perpindahan. Evaluasi dilakukan saat portofolio idle dan calon baru M memerlukan feed BTC yang siap. Mode aktif dipertahankan ketika bukti yang diperlukan tidak tersedia.

Pada start 2023, kedua biaya mencatat I→M pada 18 Januari, M→X pada 27 Oktober, dan X→M pada 12 Desember. Bukti tidak lengkap pada 789/884 evaluasi normal dan 797/890 stress. Pada continuous 2012–2026, bukti tidak lengkap pada 3.028/3.222 evaluasi normal dan 3.001/3.223 stress. Satu perpindahan I→M di masing-masing jalur continuous menghasilkan ledger dan saldo yang identik dengan CP136A standalone. Perpindahan mode itu tidak menambah profit pada continuous yang diuji.

F4A+B memberi USD 30.826,99 dan USD 17.935,35 pada start 2023, serta USD 28.941,14 dan USD 24.129,62 pada start 2024, dengan input fisik bersama. Rasio saldo 2024 terhadap 2023 menjadi 0,94 dan 1,35, dari 38,36 dan 58,29 pada F3. Start 2025 menghasilkan USD 88,26 dan USD 79,55 dan mempertahankan ledger F3. Kasus ini masih memerlukan pemulihan akun kecil. F3 juga mengalami sensitivitas biaya besar pada 2018 dan pelanggaran DD pada start 2020, 2021 atau 2022.

Kandidat yang diajukan sebagai pengganti harus memakai satu kebijakan kausal untuk seluruh start. Uji kembali biaya normal dan stress untuk 15 start serta continuous dengan input yang identik dalam tiap pasangan. Saldo akhir masing-masing harus memenuhi atau melampaui F3, disertai peningkatan nyata pada start lemah dan kelulusan DD serta margin. Rekonsiliasi ledger, kausalitas dan verifikasi receipt tetap berlaku. Semua kekurangan bukti dicatat di matriks. Target pertumbuhan dan syarat kualifikasi produksi tetap berlaku.

[Protokol AB_GLOBAL](AB_GLOBAL_MATRIX_PROTOCOL_20261217.md) mengunci satu daftar cohort native dan konfigurasi kandidat yang sama untuk matriks berikutnya.
