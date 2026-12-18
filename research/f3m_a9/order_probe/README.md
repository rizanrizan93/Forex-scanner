# Rizan F3 Medium cTrader DEMO order probe

Probe mengirim satu market order bervolume minimum broker dengan SL/TP, memeriksa identitas posisi yang dikembalikan, lalu meminta penutupan posisi itu. Tujuannya menguji jalur submit, respons dan penutupan di FP Markets DEMO. Arah dan proteksi berasal dari parameter operator. Selector F3 Medium masih berjalan di runtime replay dan belum menjadi sumber order probe ini.

1. Unduh [RizanF3mDemoOrderProbe.algo](releases/RizanF3mDemoOrderProbe.algo) dan impor ke cTrader Desktop. Pilih instance **lokal**, akun **FP Markets DEMO hedged**, dan chart XAUUSD, EURUSD atau BTCUSD saat pasar buka.
2. Masukkan nomor akun DEMO di parameter lokal `Expected DEMO account`. Isi `One-time ID` dengan ID unik huruf kapital atau angka, pilih arah, dan masukkan SL serta TP dalam pip.
3. Set `Arm one DEMO round trip` ke **Yes**, lalu start. Cek `OPEN_CONFIRMED` dan `CLOSE_CONFIRMED` di log. Jika hasil tidak terkonfirmasi, cek posisi dan histori sebelum menjalankan tes lain.

Probe berhenti setelah satu percobaan. Klaim ID disimpan ke disk sebelum submit untuk mencegah pengiriman ulang pada instance lokal. Jalur order ditolak pada akun LIVE, backtest, cloud, akun netted, dan apabila proyeksi margin melampaui 50% ekuitas. Build dan fixture lokal menguji penjagaan jalur order. Verifikasi fill dan close aktual membutuhkan terminal DEMO yang terhubung.

[Build GitHub Actions](https://github.com/rizanrizan93/Forex-scanner/actions/runs/50389379673) · [Bukti dan hash](BUILD_EVIDENCE.json)
