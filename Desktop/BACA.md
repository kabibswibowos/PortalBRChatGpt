# Portal HR (desktop)

## File yang ada (semuanya dibutuhkan)
| File | Fungsi |
|---|---|
| `app_qt.py` | Aplikasi utama (jalankan atau build dari sini) |
| `backend_appwrite.py` | Penghubung ke Appwrite |
| `logic.py`, `config.py` | Aturan jam kerja dan pengaturan koneksi |
| `ikon.py`, `portal_hr.ico` | Ikon aplikasi |
| `jadwal_hr.py`, `pemberitahuan_hr.py` | Jendela Jadwal dan Pemberitahuan |
| `Build_PortalHR.bat` | Membuat `PortalHR.exe` |

## File yang harus Anda siapkan sendiri
`apikey.txt` berisi API key Appwrite, diletakkan di folder yang sama dengan `app_qt.py` (atau dengan `PortalHR.exe`). Jangan diunggah ke GitHub.

## Menjalankan
- Langsung: `py app_qt.py`
- Jadi exe: klik `Build_PortalHR.bat`, hasilnya `dist\PortalHR\PortalHR.exe`

## Push notification FCM (1.4.17)
- APK menggunakan Firebase Cloud Messaging hanya untuk delivery push; isi notifikasi resmi tetap tersimpan di Appwrite.
- Daftarkan Android app Firebase dengan applicationId yang dipakai source ini (`com.portalbr`).
- Saat build APK, isi environment/secrets `BELGINDO_FCM_API_KEY`, `BELGINDO_FCM_APP_ID`, `BELGINDO_FCM_PROJECT_ID`, dan `BELGINDO_FCM_SENDER_ID`. Workflow GitHub membaca keempat secret tersebut. Jika kosong, APK tetap dapat berjalan tetapi tidak mendaftarkan token/push.
- HR Desktop: install `google-auth` dari `requirements-fcm.txt`, lalu letakkan service-account JSON khusus Firebase Cloud Messaging di samping executable/source sebagai `fcm-service-account.json`, atau set `BELGINDO_FCM_SERVICE_ACCOUNT` ke path file tersebut.
- Service-account JSON tidak boleh dimasukkan ke ZIP source, Git, APK, atau dibagikan ke karyawan. Batasi izin IAM ke Firebase Cloud Messaging API saja.
- Push dikirim setelah baris notifikasi berhasil disimpan di Appwrite. Jika konfigurasi FCM tidak tersedia/gagal, notifikasi Appwrite tetap ada dan dapat dibaca saat aplikasi dibuka.

## Status Sistem (1.4.17)
- Buka Dashboard HR > Status Sistem untuk memeriksa endpoint Appwrite, tabel Database, Function `api` (health probe), bucket Storage, dan keberadaan file konfigurasi FCM Desktop.
- Pemeriksaan berjalan di worker thread agar jendela HR tidak membeku saat jaringan lambat.
- Jika Function tidak dapat dijalankan, periksa scope API key Desktop untuk Functions execution. Status tidak dapat diperiksa tidak otomatis berarti layanan mati.
- Health probe Function tidak mengembalikan data karyawan; hanya status layanan dan database.
