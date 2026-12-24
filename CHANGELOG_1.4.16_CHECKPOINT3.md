# 1.4.16 Checkpoint 3 — APK Karyawan + Function API

## Perubahan APK
- Tab Notifikasi mengambil daftar pesan yang memang ditujukan kepada UID karyawan, termasuk pesan umum.
- Status belum dibaca/dibaca berasal dari Appwrite server-side; saat kartu dibuka APK meminta server mencatat bukti baca.
- Tab yang sama menampilkan surat peringatan milik akun yang sedang login: jenis, nomor, tanggal, alasan, keterangan, status diterbitkan/dicabut, dan alasan pencabutan.
- Build metadata dinaikkan menjadi versionCode 26 / versionName 1.4.16.

## Perubahan Function API
- `pemberitahuan`: hanya mengembalikan pesan umum dan pesan yang targetUid-nya sama dengan UID login; pesan arsip disembunyikan. Data menyertakan id dan status baca server-side.
- `tandai_notifikasi_dibaca`: memvalidasi ID, memastikan pesan memang umum atau milik UID pemanggil, lalu mencatat bukti baca idempotent.
- `surat_peringatan_saya`: hanya membaca SP dengan UID milik sesi login, tidak menerima UID target dari klien.
- ID notifikasi lama dengan panjang 24 digit hex tetap didukung agar data historis tidak rusak.

## Pengujian dan batasan
- Python server API lolos `py_compile`.
- Tidak tersedia Gradle/Android SDK pada lingkungan ini, sehingga Kotlin/Android belum dibuild.
- Belum ada uji end-to-end terhadap Appwrite live atau perangkat Android.
- Checkpoint 1 (skema) harus diterapkan sebelum Function API baru aktif.
