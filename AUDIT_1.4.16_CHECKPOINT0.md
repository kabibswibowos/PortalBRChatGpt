# Belgindo Attend 1.4.16 — Checkpoint 0: Audit Source

Basis: BelgindoAttend_1.4.15_Checkpoint2.zip.

## Temuan
1. Desktop saat ini mempunyai pemberitahuan global (`pemberitahuan`) dengan kolom `judul`, `isi`, `waktu`; dapat dikirim ke seluruh karyawan dan dihapus. Belum ada target karyawan, status baca server-side, jenis pesan, atau status arsip.
2. APK membaca pemberitahuan melalui Function API `pemberitahuan`. Endpoint hanya mengembalikan tiga kolom dan menyaring akun aktif; belum memfilter penerima karena datanya global.
3. Status sudah dibaca di APK disimpan lokal melalui SharedPreferences. Ini tidak tersinkron antarperangkat dan tidak dapat menjadi bukti baca di Desktop HR.
4. Belum ditemukan modul surat peringatan (SP) terpisah. Dokumen SP memerlukan tabel khusus dan audit append-only.
5. Audit log tersedia dan dipakai untuk sejumlah aktivitas; skema `audit_log` membatasi `meta` 1000 karakter.
6. Appwrite endpoint/project/database tetap mengikuti konfigurasi existing: Singapore endpoint, project `6b28d1ee00115d5b8027`, database `belgindo`.

## Keputusan implementasi
- Pertahankan tabel pemberitahuan lama agar kompatibel; tambahkan targetUid, kategori, status, archivedAt, dan pembuat.
- Tambahkan tabel `surat_peringatan` untuk dokumen SP, serta `notifikasi_baca` untuk bukti baca server-side.
- Semua akses APK tetap melalui Function API yang memverifikasi `x-appwrite-user-id`; jangan membuka tabel langsung ke klien.
- SP bersifat immutable untuk karyawan; koreksi/pencabutan dilakukan sebagai aksi tercatat, bukan menghapus rekam awal.
- Push notification bukan bagian 1.4.16; tetap menjadi ruang lingkup 1.4.17.

## Batas audit
Audit ini berbasis inspeksi source ZIP, bukan koneksi live ke Appwrite. Tidak ada data produksi yang dibaca atau diubah.
