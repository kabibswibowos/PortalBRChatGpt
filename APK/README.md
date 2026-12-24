# PortalBR — Android Karyawan, Desktop HR, dan Backend Appwrite

## Arsitektur aktif
- Android: `android/` (Kotlin + Jetpack Compose), package `com.portalbr`.
- Desktop HR: `desktop/` (Python).
- Backend utama: Appwrite Function `api` pada `server/functions/api/main.py`.
- Database utama: Appwrite TablesDB database `belgindo`.
- File/foto: Appwrite Storage bucket `berkas`.
- Login: Google OAuth melalui Appwrite Account.
- FCM hanya boleh digunakan sebagai layanan pengiriman notifikasi jika kelak diaktifkan; bukan database atau backend function.

Firebase Functions, Firestore, dan Supabase bukan lagi backend aktif proyek ini.

## Deploy backend Appwrite
1. Pastikan Function Appwrite bernama `api` menggunakan runtime Python yang sesuai dengan `server/functions/api/requirements.txt`.
2. Salin seluruh isi folder `server/functions/api/` sebagai source Function.
3. Atur Function API scopes: TablesDB read/write, Storage read/write, dan Users read (untuk mengambil email saat pendaftaran). Function memakai header `x-appwrite-key` yang disediakan runtime Appwrite; jangan menaruh API key server di APK.
4. Pastikan project/database/bucket sesuai konstanta di `main.py`: project `6b28d1ee00115d5b8027`, database `belgindo`, bucket `berkas`.
5. Deploy Function `api` setelah mengganti source.
6. Jalankan `server/tambah_skema_appwrite.py` hanya dari komputer admin yang menyimpan `apikey.txt` di folder `server`. Skrip mempertahankan baris `dok/office` yang sudah ada dan mengunci permission tabel agar klien tidak menulis langsung.

## Build Android
- Buka folder `android/android` di Android Studio.
- Package/application ID tetap `com.portalbr`.
- Java/Kotlin target 17.
- Alternatif: GitHub Actions workflow `android/.github/workflows/2-apk.yml`.
- Keystore disimpan sebagai GitHub Secret; jangan commit file keystore atau API key.

## Urutan pengujian setelah deploy
1. Login Google; pastikan sesi Appwrite terbentuk.
2. Muat profil dan konfigurasi kantor melalui aksi `saya`.
3. Uji pendaftaran KTP melalui `daftar`.
4. Uji konfirmasi wawancara melalui `konfirmasi`, lalu unggah foto master melalui `unggah` dan simpan embedding melalui `wajah`.
5. Uji absensi melalui `absen`; server memvalidasi perangkat, umur/akurasi GPS, radius khusus check-in, dan ambang skor yang dikirim aplikasi. Check-out tidak dibatasi radius kantor agar karyawan dapat absen pulang dari perjalanan atau rumah.
6. Uji `hariIni`, `riwayat`, `libur`, `pemberitahuan`, izin, izin terlambat, dan lembur.
7. Pastikan Desktop HR membaca absensi, pengajuan, lampiran, dan keputusan yang sama.

## Catatan penting
- Radius kantor dan akurasi GPS berasal dari `dok/office`; skrip skema tidak boleh menimpa pengaturan HR. Radius hanya diberlakukan pada check-in, bukan check-out.
- Skor kemiripan dan anti-spoof saat ini dihitung di APK lalu dikirim ke Function. Function memeriksa rentang dan ambangnya, tetapi belum menjalankan ulang model biometrik dari foto di server. Karena itu, APK yang dimodifikasi masih berpotensi memalsukan skor; jangan menganggap ini sebagai verifikasi biometrik server-side yang tahan manipulasi.
- Default radius 100 meter dan akurasi maksimum 50 meter hanya nilai awal, bukan nilai yang dipaksakan pada data kantor.
- Notifikasi belum menggunakan FCM aktif; tab notifikasi membaca tabel Appwrite `pemberitahuan`.
- Jangan membagikan `apikey.txt`, kredensial Appwrite, atau keystore.
