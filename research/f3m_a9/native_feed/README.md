# F3 Medium native growth shadow di cTrader

`RizanF3mNativeGrowthShadow.algo` menjalankan SOURCE15 dan paired trial CP12A/CP103/CP117 pada tick EURUSD dan XAUUSD. Kandidat growth EURUSD, XAUUSD, dan BTCUSD dihitung dengan source A7 dan komponen CP205C yang diverifikasi dari artifact 16684711102. BTCUSD punya watermark sendiri agar feed dapat berlanjut saat kedua pasar lainnya tutup. Sinkronisasi ketiga simbol untuk keputusan portofolio masih perlu diuji.

Callback tick membentuk OHLC bid dan merekam quote pertama. Generator diberi close sebelumnya sebelum melihat quote untuk menit berikutnya. Dalam sesi aktif, close menunggu setiap feed terkait maju. Feed berhenti bila tick datang terlambat atau watermark berhenti. Bar kosong tidak diisi. Uji lokal membuktikan impuls BTC H4 baru terlihat oleh generator setelah bar ditutup.

Log `F3M_NATIVE_GROWTH_SHADOW` mencatat jumlah menit dan kandidat native. Log `F3M_NATIVE_SEED_SHADOW` mencatat kandidat SOURCE15 serta hasil trial. Kandidat growth mentah mencakup proposal yang belum melalui router, filter XAU atau aturan wallet. Warm-up dari histori broker, 18 wallet finansial, selector, pemulihan state, dan submit broker masih menunggu integrasi. cBot berhenti saat dijalankan pada akun LIVE.

Build membutuhkan `F3mProtectedSource` yang menunjuk ke artifact CP205C setelah checksum diverifikasi. Workflow GitHub mengambil dan memverifikasi artifact tersebut sebelum membangun Algo.
