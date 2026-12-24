# Belgindo Attend 1.4.16 — Notifikasi Personal & Surat Peringatan

Basis source: Belgindo Attend 1.4.15 Checkpoint 2.

## Isi rilis
- Pengumuman umum tetap kompatibel dengan tabel `pemberitahuan` lama.
- HR Desktop dapat mengirim pemberitahuan kepada semua karyawan aktif atau satu UID tertentu.
- Status arsip menggunakan soft archive dan dicatat pada audit log.
- HR Desktop dapat menerbitkan SP1/SP2/SP3, melihat riwayat, dan mencabut surat dengan alasan.
- SP disimpan di tabel khusus dan hanya dikirim ke pemilik UID melalui Function API.
- APK menyimpan status baca notifikasi di server dan menampilkan riwayat SP akun sendiri.
- Android versionName 1.4.16, versionCode 26.

## Urutan deployment wajib
1. Backup database `belgindo` dan source Function aktif.
2. Jalankan `APK/server/tambah_skema_appwrite.py` dari komputer admin dengan `apikey.txt` yang mempunyai izin TablesDB read/write. Skrip menambah tabel/kolom/indeks dan tidak menghapus tabel lama.
3. Deploy `APK/server/functions/api` ke Appwrite Function bernama `api`; pastikan scope TablesDB read/write dan runtime memiliki `x-appwrite-key`.
4. Jalankan Desktop HR versi source ini. Letakkan `apikey.txt` di folder Desktop yang sesuai.
5. Build APK dari folder `APK/android` menggunakan Android SDK/Gradle pada komputer build.
6. Uji dengan akun karyawan uji dan jangan memakai SP produksi untuk pengujian.

## Uji penerimaan minimum
- Pengumuman global terlihat pada dua akun uji aktif.
- Pesan personal terlihat hanya pada akun target; akun kedua tidak melihatnya.
- Pesan arsip tidak tampil lagi.
- Membuka pesan mengisi `notifikasi_baca`; status tetap dibaca setelah logout/login dan pada perangkat kedua.
- SP1/SP2/SP3 terlihat hanya pada akun pemiliknya.
- Karyawan A tidak dapat membaca SP karyawan B dengan mengubah request body.
- Pencabutan mengubah status menjadi retracted, mempertahankan data surat, alasan pencabutan, dan audit.
- Akun nonaktif tidak menerima feed notifikasi biasa.

## Batasan yang diketahui
- Identitas operator Desktop masih berasal dari `BELGINDO_HR_OPERATOR` atau akun OS yang belum terverifikasi; belum menjadi autentikasi HR individual.
- Pencatatan data dan audit di Appwrite bukan transaksi atomik. Jika audit gagal setelah perubahan utama, perlu rekonsiliasi.
- Notifikasi belum push. Push notification, pemantauan server, dan backup otomatis tetap untuk 1.4.17.
- SP disimpan sebagai data terstruktur, belum menghasilkan PDF bertanda tangan atau tanda terima digital.
- Belum dilakukan build APK, uji GUI Windows, deployment Function, atau uji Appwrite live dalam lingkungan ini.
