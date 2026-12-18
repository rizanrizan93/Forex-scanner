# Bridge portofolio F3 Medium

Kontrak A9 mematok native frozen `f2878471425b6371b384c1f88ba43677a5a83a83`. XAUUSD, EURUSD, dan BTCUSD menggunakan satu lease per akun dan checkpoint CAS yang disimpan di SQLite. Bridge menyimpan klaim order sebelum mengembalikan `RESERVED`. Pengulangan ID mengembalikan `RECONCILE`, termasuk setelah restart. Satu intent menunggu konfirmasi pada satu waktu. Batas posisi terbuka ditentukan engine. Bridge mencatat konfirmasi yang dikirim cBot dan tidak memiliki akses ke akun broker.

## Uji VPS terisolasi

1. Untuk uji DEMO, jalankan service baru dari checkout A9 di `/opt/rizan-f3m` dengan dependency `websockets==15.0.1`. Template systemd membuat direktori state terpisah. Berikan `F3M_BRIDGE_PORT=25353` atau port lokal yang tersedia, `F3M_BRIDGE_ACCOUNTS` berisi nomor akun DEMO, dan `F3M_BRIDGE_TOKEN` unik minimal 32 karakter di environment file dengan izin terbatas.
2. Tambahkan file lokasi nginx ke virtual host TLS dan sesuaikan port dengan service. Jalankan `nginx -t` sebelum reload. Target WebSocket adalah `wss://<host>/f3m/portfolio` pada port TLS host yang digunakan. Service Python hanya bind ke loopback. Sinkronkan jam VPS dan terminal. Probe menolak snapshot dengan selisih lebih dari 10 detik atau timestamp yang masih di masa depan bagi bridge.
3. Jalankan [probe order DEMO](../bridged_order_probe/README.md) pada instance lokal cTrader Desktop dengan database latihan yang baru. Periksa hasil submit dan close pada log cTrader serta kecocokan order pada akun DEMO.

Loopback Python menguji CAS, batas margin, konflik lease, checkpoint versi lama, dan pemulihan klaim ketika proses restart. Fixture C# menguji hello, save, reserve, penolakan duplikat, resolve, serta ping pada server Python. Holdout ini belum mencakup TLS/nginx pada VPS aktual, fill broker, atau adapter tick strategi F3 Medium.

Bila koneksi terputus setelah `RESERVED`, buka state bersama dan cocokkan ID order dengan Positions dan History broker sebelum menyelesaikan klaim. Jangan menggunakan ulang ID order yang ambigu. Direktori dan token F3M khusus dipisahkan dari bridge BUY050.
