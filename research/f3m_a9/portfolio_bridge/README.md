# Bridge portofolio F3 Medium

Kontrak A9 mematok native frozen `f2878471425b6371b384c1f88ba43677a5a83a83`. XAUUSD, EURUSD, dan BTCUSD menggunakan satu lease per akun dan checkpoint CAS yang disimpan di SQLite. Bridge menyimpan klaim order sebelum mengembalikan `RESERVED`. Pengulangan ID mengembalikan `RECONCILE`, termasuk setelah restart. Satu intent menunggu konfirmasi pada satu waktu. Batas posisi terbuka ditentukan engine. Bridge mencatat konfirmasi yang dikirim cBot dan tidak memiliki akses ke akun broker.

## Uji VPS terisolasi

1. Untuk uji DEMO, jalankan service baru dari checkout A9 di `/opt/rizan-f3m` dengan dependency `websockets==15.0.1`. Template systemd membuat direktori state terpisah. Berikan `F3M_BRIDGE_PORT=25353` atau port lokal yang tersedia, `F3M_BRIDGE_ACCOUNTS` berisi nomor akun DEMO, dan `F3M_BRIDGE_TOKEN` unik minimal 32 karakter di environment file dengan izin terbatas.
2. Tambahkan file lokasi nginx ke virtual host TLS dan sesuaikan port dengan service. Jalankan `nginx -t` sebelum reload. Target WebSocket adalah `wss://<host>/f3m/portfolio` pada port TLS host yang digunakan. Service Python hanya bind ke loopback. Sinkronkan jam VPS dan terminal. Probe menolak snapshot dengan selisih lebih dari 10 detik atau timestamp yang masih di masa depan bagi bridge.
3. Jalankan [probe order DEMO](../bridged_order_probe/README.md) pada instance lokal cTrader Desktop dengan database latihan yang baru. Periksa hasil submit dan close pada log cTrader serta kecocokan order pada akun DEMO.

Loopback Python menguji CAS, batas margin, konflik lease, checkpoint versi lama, dan pemulihan klaim ketika proses restart. Fixture C# menguji hello, save, reserve, penolakan duplikat, resolve, serta ping pada server Python. Holdout ini belum mencakup TLS/nginx pada VPS aktual, fill broker, atau adapter tick strategi F3 Medium.

Bila koneksi terputus setelah `RESERVED`, buka state bersama dan cocokkan ID order dengan Positions dan History broker sebelum menyelesaikan klaim. Jangan menggunakan ulang ID order yang ambigu. Direktori dan token F3M khusus dipisahkan dari bridge BUY050.

## Verifikasi endpoint VPS

Route yang disiapkan untuk F3 Medium adalah `wss://rizan-bridge.duckdns.org:25345/f3m/portfolio`. Audit awal pada 19 Desember 2026 menerima HTTP 502 karena route nginx dan service F3M belum tersedia. [Deploy VPS](https://github.com/rizanrizan93/Forex-scanner/actions/runs/50432298712) berhasil memasang service dan mengonfirmasi koneksi TLS dari luar VPS. Endpoint menolak sesi akun dengan status `F3M_PORTFOLIO_DISABLED` selama mode pemeriksaan koneksi.

Jalankan `python -m research.f3m_a9.portfolio_bridge.check_wss wss://rizan-bridge.duckdns.org:25345/f3m/portfolio` untuk memeriksa TLS, upgrade WebSocket, dan identitas layanan. Probe ini bebas token, tidak mengambil lease, dan tidak berinteraksi dengan broker. [Audit GitHub](../../../.github/workflows/f3m-vps-bridge-audit.yml) juga memeriksa apakah route nginx, unit systemd, dan listener loopback tersedia melalui SSH yang telah dikonfigurasi.

Router .NET memanggil broker hanya setelah reservasi durabel. Hasil yang benar-benar tidak mengirim order dapat ditutup sebagai tidak terkirim. Jika hasil submit belum pasti, klaim tetap terbuka dan order baru tertahan hingga rekonsiliasi.

[Provisioning WSS](../../../.github/workflows/f3m-vps-wss-health.yml) memasang service terpisah dalam mode health-only. Mode ini menolak seluruh sesi portofolio dan hanya menjawab probe kesehatan. Workflow memeriksa ulang koneksi TLS publik dan memulihkan konfigurasi bila verifikasi gagal. Autentikasi portofolio memerlukan konfigurasi akun dan token F3M terpisah setelah port native dan kualifikasi DEMO.

## Pemulihan sesi dan event order

Klien memakai lease yang sama saat menyambung ulang. Heartbeat dan baca event dapat diulang otomatis. Batas pemulihan 60 detik memberi waktu bagi lease lama untuk kedaluwarsa bila VPS masih mencatat instance sebelumnya. Respons reconnect membawa checkpoint dan klaim order yang masih terbuka. Proses harus merekonsiliasi klaim itu dengan data posisi broker sebelum sesi boleh mengirim order baru.

SQLite menyimpan event reservasi, konfirmasi posisi, konfirmasi tidak terkirim, dan konfirmasi penutupan. Nomor urut terpisah per akun. Setelah putus, klien membaca kembali mulai dari nomor terakhir yang telah diproses. Pengujian lokal membuang respons setelah reservasi tersimpan dan membuktikan callback broker tidak dipanggil ulang. Pengujian juga memutus baca event dan heartbeat, memulihkan checkpoint, dan menolak catatan close ganda.

Event ini mencatat siklus order. Tick harga tetap datang dari cTrader. Endpoint VPS yang sudah terpasang masih melayani health check dan menolak sesi akun. Belum ada build F3 Medium untuk order LIVE.

## Jurnal replay engine — checkpoint 19 Desember 2026

`journal_append` menyimpan batch masukan engine secara atomik dalam SQLite dengan lease akun yang sama. Setiap stream memiliki nomor urut sendiri. Pengulangan batch setelah ACK hilang diterima hanya bila seluruh isinya identik; konflik atau lompatan nomor ditolak. `journal_read` mengembalikan halaman berurutan yang dibatasi ukuran. Jurnal terpisah dari event order dan tidak mengirim order broker.

`DurableReplayJournal` memutar ulang jurnal sampai selesai sebelum mengizinkan append. Sambungan yang putus setelah commit dapat pulih dan mengirim ulang batch yang sama. Append dengan hasil yang masih ambigu menghentikan penulisan berikutnya. `CloudPortfolioWire` memakai SDK `WebSocketClient` pada port 25345 dan menjadwalkan operasi socket di thread utama cTrader; pemanggil harus await dari koordinator asinkron.

Uji lokal mencakup restart database, ACK hilang, pemisahan akun/stream, konflik payload, lease salah, serta interoperabilitas C#–Python. Proyek native net6.0 sudah menautkan protokol dan transport Cloud ini. `RizanF3MediumRobot.OnStart` masih memakai `BrokerJournal` lokal dan belum memakai jurnal Cloud atau `NativeRecoveryBootstrap`; belum ada klaim kesetaraan freeze atau hasil Cloud untuk jurnal baru ini. VPS publik tetap dalam mode health-only.
