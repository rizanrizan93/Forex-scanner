# F4S continuous normal — status 17 Desember 2026

Matriks rolling 30/30 lengkap dan continuous stress 2× telah direkonsiliasi. Total 31/32 hasil terminal sah. Lihat [pemilihan engine](ENGINE_SELECTION_20261217.md), [tabel saldo 2012–2026](ROLLING_BALANCE_COMPARISON_2012_2026.csv) dan [arsip bukti](NATIVE_EVIDENCE_STORAGE_20261217.md).

Continuous F4S normal masih berjalan ketika executor kehilangan koneksi. Log terakhir yang teramati mencapai 2 Juni 2025 dan mencatat 98.631 permintaan order. Nilai bulanan adalah progres runtime. Belum ada receipt terminal normal yang dapat diperiksa. Pemulihan sesi command melebihi waktu tunggu dan startup pengganti gagal dengan `409 environment_offline`.

Setelah workspace kembali, periksa receipt `F4S_CONTINUOUS_B_cost1.json.gz` dan jejak metriknya sebelum memulai ulang. Semua arm rolling, continuous stress, F4U 2024, dan F4A+B 2025 sudah tersedia. Pulihkan hanya runtime dan data yang diperlukan untuk arm normal yang tersisa, dengan konfigurasi kontinu USD 100 sampai cutoff 9 Oktober 2026. Rujuk [cara melanjutkan F4S](F4S_RESUME_START_HERE.md).

F3 tetap menjadi acuan terkuat pada matriks rolling penuh serta continuous stress yang terverifikasi. F4S telah melampaui batas floating DD di continuous stress. F4A+B tetap menjadi pembanding adaptif untuk pilot 2023–2024. Status LIVE masih belum dikualifikasi.
