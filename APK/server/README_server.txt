PORTALBR — BACKEND APPWRITE

Backend aktif hanya Function Appwrite `api` pada folder functions/api.
Database: belgindo. Bucket Storage: berkas.

Deployment:
1. Deploy isi functions/api ke Function Appwrite bernama api.
2. Atur Function API scopes: TablesDB read/write, Storage read/write, dan Users read. Runtime Appwrite menyediakan header `x-appwrite-key` untuk Function.
3. Jalankan tambah_skema_appwrite.py dari komputer admin dengan apikey.txt.
4. Jangan deploy Firebase Functions/Firestore. Source Firebase lama sudah dikeluarkan dari proyek.

Penting:
- UID pengguna diambil dari header identitas Appwrite, bukan dari body request.
- Pastikan bucket Storage `berkas` privat (tanpa izin baca publik). Semua operasi data dilakukan melalui Function server atau HR Desktop dengan API key.
- Jangan masukkan API key ke APK.
- Skrip skema mempertahankan konfigurasi dok/office yang sudah ada.

1.4.17 Checkpoint 1 — FCM device registry:
- Tambah tabel fcm_devices melalui tambah_skema_appwrite.py.
- Function api mendukung register_fcm_token dan unregister_fcm_token.
- UID selalu berasal dari header identitas Appwrite; jangan kirim/percaya UID dari body.
- Token hanya alamat pengiriman push, bukan bukti login atau identitas.
- Checkpoint ini belum mengirim push; pengiriman FCM masuk Checkpoint 2.


Backup/restore 1.4.17:
- Instal dependensi dengan py -3 -m pip install -r requirements-backup.txt.
- Simpan password backup melalui py -3 set_backup_password.py (Windows Credential Manager).
- Jalankan backup_appwrite.py untuk backup terenkripsi; setup_backup_task.ps1 membuat jadwal harian 02:00.
- Restore hanya ke database/bucket kosong; baca BACKUP_RESTORE.md sebelum menjalankan.
