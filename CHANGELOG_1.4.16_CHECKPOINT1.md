# 1.4.16 Checkpoint 1 — Skema Appwrite

- Memperluas tabel `pemberitahuan` dengan target penerima, kategori, status, pembuat, dan arsip. Kolom lama dipertahankan; baris lama tanpa targetUid tetap dapat diperlakukan sebagai pengumuman umum.
- Menambahkan `notifikasi_baca` untuk bukti baca server-side per UID/notifikasi.
- Menambahkan `surat_peringatan` sebagai penyimpanan terpisah dengan identitas karyawan, jenis SP, nomor surat, tanggal, alasan, keterangan, penerbit, status, serta jejak pencabutan/revisi.
- Semua tabel dibuat dengan permissions kosong; akses melalui backend tepercaya.
- Skrip bersifat idempotent untuk tabel/kolom yang sudah ada dan tidak menghapus data.

Belum dijalankan terhadap Appwrite live; perlu dijalankan oleh operator dengan API key yang sesuai.
