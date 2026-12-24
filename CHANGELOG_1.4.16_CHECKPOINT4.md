# 1.4.16 Checkpoint 4 — Audit keamanan dan paket rilis

- Memperketat aksi tandai dibaca agar menolak pesan yang sudah diarsipkan termasuk baris dengan archivedAt.
- Penerbitan/pencabutan SP tidak dinyatakan gagal hanya karena pengiriman notifikasi ikut gagal; kegagalan pengiriman dicatat sebagai audit terpisah dan diinformasikan ke HR.
- Daftar pemberitahuan Desktop menampilkan penerima dan status arsip.
- Menambahkan urutan deployment dan uji penerimaan minimum.
- Python compile berhasil untuk seluruh modul Desktop, Function API, dan skrip skema.
- Pemeriksaan statis 9 butir berhasil: tabel skema, filter kepemilikan pesan, bukti baca server, filter SP UID, integrasi APK, dan alur HR.
- ZIP diperiksa integritasnya.

Tidak dilakukan uji live Appwrite, build Gradle/Kotlin, GUI Windows, atau perangkat Android karena toolchain dan kredensial produksi tidak tersedia. Jangan anggap rilis sudah terpasang hanya karena source ZIP tersedia.
