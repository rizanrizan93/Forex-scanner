# F3 Medium v1.0.5 — histori broker dan replay dipisahkan

1. Periksa posisi terbuka dan hentikan v1.0.4 sebelum membuat instance baru.
2. Import file .algo. Pilih In the cloud, XAUUSD M1, instance key F3M105; mapping EURUSD, XAUUSD, BTCUSD. Order bawaan No. Gunakan No untuk pengujian kesiapan.
3. **Start pertama**: tunggu F3M_BROKER_TAIL_SYMBOL_SAVED untuk ketiga aset. Saat F3M_TAIL_PRELOAD_READY muncul, bot sengaja Stop. Ini bukan fault. Histori broker tertutup disimpan dalam jurnal VPS yang terpisah dari jurnal finansial. Tahap ini tidak mengirim order.
4. Tunggu sekitar 60 detik agar lease sebelumnya habis. **Start kedua pada instance yang sama**, tanpa mengganti instance key. Jangan menghapus data VPS. Log F3M_BROKER_TAIL_RESTORED membuktikan checkpoint dipakai. Engine akan mengambil arsip riset 2023–2026 dan hanya delta broker baru. Jika fase pertama terputus, simbol yang sudah selesai tersimpan akan dipakai saat pengulangan.
5. Tunggu validasi ketiga aset, admission metadata, bootstrap input, signal/financial replay, lalu F3M_READY. Started atau TailReady saja bukan tanda trading ready.
6. Kirim jurnal terbaru. Keputusan Order=Yes berada pada pengguna; pastikan pengujian runtime dan pemeriksaan akun selesai dahulu. Setelah perubahan Order, stream finansial berbeda, sedangkan tail cache dibagi dalam instance key yang sama. Cache yang terlalu lama (lebih dari 24 jam) dipersiapkan ulang.

## Bukti teknis
Audit VPS v1.0.4: lima Header startup, tidak ada Ready/Claim/Result, bridge aktif. Pengguna mengonfirmasi restart tanpa tindakan manual. Penyebab terminasi tidak diberikan platform; tekanan memori pada tahap integrasi SDK dicurigai.
V1.0.5: 30 kelompok uji lulus. Uji split arsip aktual menjadi prefix dan tail overlap simulasi (cutoff 1 Agustus 2026) merekonstruksi 4.629.231 bar serta 24 wallet; seluruh fingerprint finansial sama dengan referensi dense. Batas heap uji 128 MiB termasuk 32 MiB buffer cadangan. Uji ini menggunakan harga arsip, bukan tail broker aktual. Cloud broker, overlap semua aset dan replay penuh 2012–2026 belum terverifikasi. Jangan menganggap profit historis sebagai jaminan.

Tidak diperlukan perubahan server/bridge. Format Header/Warm/Bootstrap/Ready yang didukung server dipakai pada stream tail terpisah.
