# 1.4.16 Checkpoint 2 — Desktop HR

## Perubahan
- Dialog pemberitahuan mendukung pengiriman ke semua karyawan aktif atau satu karyawan tertentu.
- Arsip pemberitahuan menggunakan status `archived` dan `archivedAt`, bukan penghapusan fisik.
- Setiap penerbitan/pengarsipan pesan dicatat ke `audit_log`.
- Menu Desktop HR baru: Surat Peringatan.
- HR dapat menerbitkan SP1/SP2/SP3 dengan nomor, tanggal, alasan, dan keterangan.
- Riwayat SP menampilkan nama/ID karyawan, nomor, tanggal, jenis, status, dan detail melalui tooltip.
- Pencabutan SP meminta alasan, mengubah status menjadi `retracted` tanpa menghapus rekam awal, lalu mencatat audit dan membuat notifikasi personal.
- Penerbitan SP otomatis membuat notifikasi personal kepada karyawan terkait.

## Pengujian
- Pemeriksaan sintaks Python untuk seluruh modul Desktop dan skrip server berhasil.
- Belum diuji melalui GUI Windows atau koneksi Appwrite live.
- Butuh tabel/kolom Checkpoint 1 diterapkan di Appwrite sebelum fitur baru dijalankan.
- Identitas HR masih mengikuti `BELGINDO_HR_OPERATOR` atau akun OS yang belum terverifikasi, sesuai batasan backend 1.4.15.
