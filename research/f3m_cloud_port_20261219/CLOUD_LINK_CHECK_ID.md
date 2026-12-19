# Pemeriksaan koneksi cTrader Cloud

Ini pemeriksaan jaringan saja, bukan engine F3 Medium. Tidak memiliki fungsi kirim order, modify, close, otorisasi portofolio, atau parameter token. Boleh ditempel pada akun live untuk menguji jaringan karena tidak melakukan transaksi.

Impor RizanF3MediumCloudLinkCheck_20261219.algo. Tambahkan instance Cloud dari HP, biarkan URL bawaan, lalu Start satu kali. Instance berhenti otomatis setelah mendapat respons atau setelah gagal.

Salin baris log F3M_CLOUD_LINK_OK atau F3M_CLOUD_LINK_FAILED beserta detailnya. Berhenti otomatis sesudah F3M_CLOUD_LINK_OK adalah perilaku yang diharapkan.

PASS hanya membuktikan koneksi API cTrader ke TLS/WSS dan respons health. Tidak membuktikan akun telah diotorisasi, engine aktif di VPS, kesetaraan replay, pengiriman order atau kesiapan produksi.

Untuk target Cloud, kandidat lama yang memakai snapshot HTTP dan journal file lokal belum sesuai. State permanen dan input makro harus dialihkan ke layanan WSS/VPS. Tidak ada service trading yang diaktifkan dalam tahap audit ini.
