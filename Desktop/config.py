from __future__ import annotations

import os

# Konfigurasi Appwrite (selaras dengan Portal BR / Android & backend_appwrite.py)
APPWRITE_ENDPOINT = os.getenv("APPWRITE_ENDPOINT", "https://sgp.cloud.appwrite.io/v1")
APPWRITE_PROJECT_ID = os.getenv("APPWRITE_PROJECT_ID", "6b28d1ee00115d5b8027")
APPWRITE_DATABASE = os.getenv("APPWRITE_DATABASE", "belgindo")
APPWRITE_BUCKET = os.getenv("APPWRITE_BUCKET", "berkas")

# Default jam kerja & lokasi kantor (disinkronkan dengan dokumen office di Appwrite)
WORK_START = "08:00"
WORK_END = "16:00"
WORK_SITE_LATITUDE = -7.050674
WORK_SITE_LONGITUDE = 110.632633
WORK_SITE_RADIUS_METERS = 100.0
HR_CONTACT_EMAIL = "kabib.belgindo@gmail.com"

# Retensi foto absensi (hapus foto bulan sebelumnya mulai tanggal ini)
PHOTO_PURGE_DAY = 10