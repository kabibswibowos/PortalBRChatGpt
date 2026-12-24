# Backup dan Restore Appwrite — Belgindo Attend 1.4.17

## Isi backup
- Semua tabel TablesDB pada database `belgindo`: metadata tabel, kolom, indeks, dan seluruh baris.
- Metadata bucket Storage `berkas` dan seluruh file biner.
- Manifest berisi project sumber, tanggal, jumlah tabel/baris/file, dan SHA-256 setiap anggota arsip.
- Arsip ZIP memakai AES-256 (WinZip AES) melalui `pyzipper`. Backup memuat data pribadi karyawan, foto, dan dokumen; simpan secara terbatas.

## Backup manual
1. Buka terminal di `APK/server`.
2. Jalankan `py -3 -m pip install -r requirements-backup.txt` satu kali.
3. Jalankan `py -3 set_backup_password.py` untuk menyimpan password ke Windows Credential Manager milik akun Windows yang sama.
4. Pastikan `apikey.txt` tersedia di folder `APK/server`. API key harus memiliki izin read pada TablesDB dan Storage.
5. Jalankan `py -3 backup_appwrite.py` untuk uji manual.
6. Arsip tersimpan di `APK/server/backups/` atau folder `BELGINDO_BACKUP_DIR`.

Untuk jadwal otomatis, jalankan `setup_backup_task.ps1` dari PowerShell. Task dibuat harian pukul 02:00 dan berjalan saat akun Windows tersebut sedang login. Password dibaca dari Windows Credential Manager (gunakan akun Windows yang sama); jangan menulis password di file `.bat`, command history, atau repository. Task Scheduler dapat diedit untuk jadwal yang berbeda. Appwrite free tier tidak diasumsikan menyediakan scheduled function.

## Restore (hanya target kosong)
1. Siapkan project Appwrite target, database target kosong, dan bucket target (skrip akan membuat bucket bila belum ada).
2. Gunakan API key target dengan izin read/write TablesDB dan Storage. Simpan pada file yang ditunjuk `APPWRITE_API_KEY_FILE` (default `APK/server/apikey.txt`).
3. Atur `APPWRITE_ENDPOINT` bila berbeda dari Singapore endpoint.
4. Jalankan `py -3 restore_appwrite.py <backup.zip.aes> --target-project <PROJECT_ID> --target-database <DB_ID> --target-bucket <BUCKET_ID>`.
5. Masukkan password backup dan ketik konfirmasi target secara persis.
6. Skrip menolak database yang sudah memiliki tabel dan bucket yang sudah berisi file. Ini untuk mencegah overwrite data.
7. Setelah restore, jalankan smoke test login, profil, absensi, foto, cuti, notifikasi, dan surat peringatan sebelum mengalihkan produksi.

## Catatan keselamatan dan batasan
- Backup dan restore belum pernah dijalankan ke project Appwrite live dalam sesi ini.
- Restore memerlukan database target sudah dibuat terlebih dahulu. Gunakan project/database kosong, bukan database produksi yang sedang digunakan.
- Pastikan ukuran setiap file sesuai batas bucket dan kuota target. Upload Storage melalui endpoint standar; file sangat besar mungkin perlu mekanisme chunk upload.
- Uji restore berkala. File backup yang belum pernah dipulihkan belum boleh dianggap sebagai backup yang teruji.
- API key, service account FCM, dan password backup tidak boleh dimasukkan ke APK atau ZIP source.
