# Belgindo Attend / Portal BR — v1.4.13 (Build 22)

Tanggal: 23 Desember 2026

## Perubahan Dashboard Android
- Menampilkan sapaan, nama karyawan, dan jabatan pada bagian atas Dashboard.
- Menampilkan hari dan tanggal dengan ukuran huruf setara nama karyawan; tanggal berwarna merah pada hari Minggu dan tanggal libur nasional/cuti bersama yang dikenali kalender.
- Menghapus informasi label shift dan jam kerja default dari bagian atas Dashboard.
- Mengganti panel biru donker menjadi panel indikator masuk dan pulang yang lebih ringkas.
- Menghapus teks status kehadiran yang berulang serta petunjuk panjang di bawah indikator.
- Mempertahankan indikator keterlambatan.
- Menyediakan tombol absensi langsung, tombol Pengajuan Izin, dan tombol Ajukan Lembur yang muncul di area atas setelah jam kerja berakhir.
- Mengganti tombol Keluar di pojok Dashboard dengan tombol Kalender. Kalender kini dibuka melalui dialog; akses Keluar tetap tersedia dari menu navigasi.
- Mempertahankan status dan informasi proses lembur yang sudah berjalan.

## Versi aplikasi
- Android `versionName`: `1.4.13`
- Android `versionCode`: `22`
- Label versi pada Pengaturan tetap mengambil nilai langsung dari `BuildConfig`.

## Catatan audit dan pengujian
- Rilis ini berisi perubahan Dashboard dan penomoran versi.
- Temuan audit kritis terkait verifikasi biometrik di sisi server dan pengamanan kredensial API HR Desktop **belum dinyatakan selesai**. Keduanya memerlukan perubahan arsitektur dan pengujian akses Appwrite; tidak aman mengklaim selesai hanya dengan perubahan tampilan atau penyimpanan kunci lokal.
- Belum dilakukan build APK/Gradle, deployment Appwrite, atau uji perangkat pada rilis ini. Perlu verifikasi build melalui GitHub Actions dan uji alur absensi sebelum dipakai operasional.
