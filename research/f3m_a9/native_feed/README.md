# F3 Medium native seed shadow di cTrader

cBot DEMO ini memberi tick EURUSD dan XAUUSD dari SDK cTrader kepada generator SOURCE15, lalu menjalankan trial CP12A dan keputusan CP103/CP117 yang sama dengan A6D. Kedua profil dibekukan dan dimasukkan ke .algo. Pengujian aktual broker masih diperlukan.

Callback tick membentuk OHLC dari bid dan merekam bid/ask pertama sebagai quote pembukaan. Generator melihat quote pembukaan setelah close sebelumnya dilepas. Selama sesi aktif, close menunggu setiap simbol terkait mencapai menit berikutnya. Feed berhenti jika tick mundur, quote pembukaan hilang atau watermark terhenti. Sesi tertutup dapat dilewati tanpa membuat bar. Sesi dimulai pada menit lengkap pertama setelah cBot aktif dan pertumbuhan state dari sejarah broker belum diimplementasikan.

Log `F3M_NATIVE_SEED_SHADOW` mencatat menit selesai, kandidat, seed yang lolos, trial yang selesai, dan trial yang masih pending. Simulasi finansial ketiga donor, BTCUSD, pemilihan strategi F3 Medium, rekonsiliasi restart, dan order broker tetap menunggu integrasi. Program berhenti otomatis bila dijalankan pada akun LIVE.
