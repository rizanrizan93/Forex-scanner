# RIZAN F3 Medium cTrader DEMO feed probe

`RizanF3mDemoFeedProbe.algo` hanya mengamati feed pada akun FP Markets DEMO. Kode mengumpulkan statistik tick bid/ask, spread, dan event M1 tertutup untuk XAUUSD, EURUSD, serta BTCUSD. Akun LIVE dan mode backtest ditolak saat inisialisasi.

1. Unduh arsip build, ekstrak `RizanF3mDemoFeedProbe.algo`, lalu buka di cTrader Algo. [Artefak build](https://github.com/rizanrizan93/Forex-scanner/actions/runs/50323745144/artifacts/17237827959)
2. Jalankan instance pada akun FP Markets DEMO selama sesi ketiga instrumen terbuka. Isi parameter simbol sesuai nama di broker jika memiliki suffix.
3. Setelah tiga menit, salin satu baris `F3M_DEMO_FEED_PROBE_RESULT` dari Log. Baris itu memuat ringkasan pasar tanpa nomor akun atau token.

SHA-256 `ccb09fda98bd7b70cb8fc4255a057bbb1b3a8ad3464bc8378e6b86b0c3e07952`. Build SDK dan verifikasi hash telah lulus. Pengamatan di terminal FP Markets DEMO masih menunggu log dari instance aktif. Kualifikasi engine F3 Medium dan eksekusi DEMO tetap terbuka. [Bukti pengujian](A9_DEMO_FEED_PREFLIGHT_BUILD.json)

Probe GitHub Actions lewat cTrader Open API memakai koneksi DEMO dan allowlist protokol baca. Percobaan pertama berhenti saat membaca status token. Backend Turso kemudian memberi akses ke tahap pemeriksaan grant DEMO. cTrader kemudian menolak akses OAuth yang tersimpan. Pengamat Algo dapat dijalankan langsung pada instance FP Markets DEMO tanpa alur OAuth Open API. [Percobaan awal](A9_OPEN_API_DEMO_PREFLIGHT_01.json) · [Bukti percobaan kedua](A9_DEMO_FEED_PREFLIGHT_BUILD.json) · [Diagnosis penolakan OAuth](A9_OPEN_API_DEMO_GRANT.json)
