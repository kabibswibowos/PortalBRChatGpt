# Belgindo Attend 1.4.15 — Checkpoint 2

## Scope
Penyelesaian tampilan dan riwayat siklus karyawan pada Desktop HR, serta perhitungan saldo dan pemotongan cuti.

## Penyelesaian siklus karyawan
- Detail karyawan menampilkan status masa kerja saat ini dan riwayat perubahan status dari `audit_log`.
- Riwayat menampilkan status asal/tujuan, tanggal efektif, waktu pencatatan WIB, alasan, dan pencatat.
- Form perubahan status meminta alasan dan tanggal efektif (format `YYYY-MM-DD`).
- Status yang tersedia: `active`, `leave`, `inactive`, `terminated`.
- Pendaftar (`pending`, `invited`, `face_ready`) tetap wajib melalui alur rekrutmen.
- Karyawan berstatus `terminated` tidak dapat diaktifkan kembali lewat editor status biasa.

## Aturan saldo dan pemotongan cuti
- Kuota tahunan: 12 hari; pengurangan Lebaran: 6 hari; saldo awal yang tersedia: 6 hari.
- Hari Selasa–Jumat: potong 1 hari per tanggal.
- Hari Senin, Sabtu, atau tanggal merah: potong 3 hari per tanggal. Jika tanggal memenuhi lebih dari satu kondisi, tetap dihitung 3 (tidak dijumlahkan berulang).
- Minggu: tidak dipotong dan ditampilkan sebagai peringatan bahwa cuti tidak boleh diambil pada hari tersebut.
- Setiap tanggal khusus dalam rentang pengajuan kini dihitung sendiri-sendiri; sebelumnya beberapa tanggal khusus dalam satu rentang keliru hanya menghasilkan satu potongan 3 hari.
- Pengajuan ditolak tidak mengurangi saldo. Pengajuan menunggu ditampilkan sebagai estimasi terpisah dan belum mengurangi saldo tersedia. Pengajuan disetujui mengurangi saldo.
- Perhitungan saldo ditampilkan pada daftar pengajuan Tidak Masuk/Cuti di Desktop HR.

## Validasi yang dilakukan
- `py_compile` berhasil untuk modul Python Desktop, Appwrite Function, dan skrip skema.
- Uji logika manual: rentang Senin–Minggu dengan Senin dan Sabtu khusus menghasilkan potongan 10 hari (3 + 1 + 1 + 1 + 1 + 3; Minggu 0).
- Uji tanggal merah pada hari Jumat menghasilkan potongan 3 hari.
- Belum dilakukan build APK, uji GUI di Windows, atau uji integrasi ke Appwrite live.

## Batasan yang perlu diketahui
- Identitas pencatat audit saat ini berasal dari `BELGINDO_HR_OPERATOR` atau nama akun OS Desktop; ini belum membuktikan identitas HR melalui autentikasi individual.
- Perubahan status dan penulisan audit menggunakan dua operasi Appwrite terpisah, belum transaksi atomik.
- Tanggal efektif dicatat sebagai metadata; perubahan status terjadwal di masa depan belum dijalankan otomatis.
- Kebijakan cuti di atas mengikuti aturan yang tercantum dalam dokumen pembahasan proyek; jangan mengubahnya tanpa keputusan HR.
