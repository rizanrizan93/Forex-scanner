# Probe order cTrader melalui bridge F3M

Probe ini mengirim satu market order berdasarkan parameter operator pada akun **FP Markets DEMO hedged**, dengan volume minimum broker dan SL/TP. Sebelum submit, cBot meminta lease, menyimpan checkpoint uji, dan menunggu reservasi yang dicatat bridge secara durabel. Setelah menerima fill yang cocok, cBot meminta close posisi tersebut. Mode LIVE, cloud, dan backtest ditolak.

Jalankan sebagai instance lokal di cTrader Desktop dengan chart XAUUSD, EURUSD, atau BTCUSD saat pasar buka dan [bridge F3M DEMO yang terisolasi](../portfolio_bridge/README.md). Gunakan database latihan kosong. Isi nomor akun DEMO, URL WSS, token bridge, ID unik, arah serta SL/TP dalam pip. Aktifkan `Arm one bridged DEMO order`. Tahap sukses di log adalah `OPEN_CONFIRMED` dan `CLOSE_CONFIRMED`. Jika ada `RECONCILE_REQUIRED` atau close yang belum terkonfirmasi, cek Positions dan History sebelum uji selanjutnya.

Build memakai SDK resmi cTrader dengan WebSocket SDK. Fill dan close pada terminal FP Markets serta koneksi ke VPS aktual masih menunggu hasil uji. Sinyal strategi native belum dihubungkan ke jalur order ini.
