# Belgindo Attend / Portal BR — Paket v1.4.13 Build 22

Paket ini adalah satu paket sumber lengkap untuk rilis `1.4.13` (`versionCode 22`).

## Perubahan utama
Lihat `CHANGELOG_v1.4.13.md`. Fokus rilis ini adalah penyederhanaan Dashboard Android, penempatan tombol absensi/lembur di area atas, dan kalender dalam dialog.

## Sinkronisasi versi
Versi Android ditetapkan di `android/android/app/build.gradle.kts`. Label pada Pengaturan membaca `BuildConfig.VERSION_NAME` dan `BuildConfig.VERSION_CODE`, sehingga tidak perlu mengubah label secara manual.

## Cara menggunakan
1. Cadangkan repository GitHub yang sekarang.
2. Ganti isi repository dengan seluruh isi ZIP ini (jangan menumpuk file lama secara selektif).
3. Commit dan jalankan workflow GitHub Actions seperti biasa.
4. Pastikan hasil build menunjukkan `1.4.13` / Build `22`.
5. Uji login, absen masuk, absen pulang, pengajuan izin, pengajuan lembur, kalender, dan pengingat sebelum rilis ke karyawan.

## Batas verifikasi
Paket belum dibuild di lingkungan ini. Temuan audit keamanan biometrik server dan kredensial HR Desktop masih terbuka; lihat changelog.
