"""Kirim pemberitahuan perusahaan ke aplikasi Portal BR."""
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QComboBox)
from PySide6.QtCore import Qt


class PemberitahuanDialog(QDialog):
    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.be = backend
        self.setWindowTitle("Pemberitahuan")
        self.resize(620, 520)
        lay = QVBoxLayout(self)
        self.judul = QLineEdit()
        self.judul.setPlaceholderText("Judul pemberitahuan")
        self.judul.setMaxLength(120)
        self.isi = QPlainTextEdit()
        self.isi.setPlaceholderText("Isi pemberitahuan untuk karyawan aktif")
        self.penerima = QComboBox()
        self.penerima.addItem("Semua karyawan aktif", "")
        try:
            for uid, e in sorted(self.be.employees().items(), key=lambda x: str(x[1].get("name") or "").lower()):
                if e.get("status") == "active":
                    self.penerima.addItem(f"{e.get('name') or uid} · {e.get('employeeId') or uid}", uid)
        except Exception as exc:
            QMessageBox.warning(self, "Pemberitahuan", f"Gagal memuat penerima: {exc}")
        lay.addWidget(self.judul)
        lay.addWidget(self.penerima)
        lay.addWidget(self.isi)
        kirim = QPushButton("Kirim pemberitahuan")
        kirim.setAutoDefault(False)
        kirim.clicked.connect(self.kirim)
        lay.addWidget(kirim)
        lay.addWidget(QLabel("Sudah terkirim"))
        self.daftar = QListWidget()
        lay.addWidget(self.daftar)
        bawah = QHBoxLayout()
        bawah.addStretch()
        hapus = QPushButton("Hapus yang dipilih")
        hapus.setAutoDefault(False)
        hapus.clicked.connect(self.hapus)
        bawah.addWidget(hapus)
        lay.addLayout(bawah)
        self.muat()

    def muat(self):
        self.daftar.clear()
        try:
            for r in self.be.notifications():
                status = " · DIARSIPKAN" if r.get("status") == "archived" or r.get("archivedAt") else ""
                target = "Semua karyawan" if not r.get("targetUid") else f"UID {r.get('targetUid')}"
                item = QListWidgetItem(f"{str(r.get('waktu', ''))[:16].replace('T', ' ')}  ·  {r.get('judul', '')}  ·  {target}{status}")
                item.setData(Qt.UserRole, r["$id"])
                item.setToolTip(f"Kepada: {r.get('targetUid') or 'Semua karyawan'}\n{r.get('isi', '')}")
                self.daftar.addItem(item)
        except Exception as exc:
            QMessageBox.warning(self, "Pemberitahuan", f"Gagal memuat: {exc}")

    def kirim(self):
        penerima = self.penerima.currentText()
        if QMessageBox.question(self, "Kirim", f"Kirim pemberitahuan kepada {penerima}?") != QMessageBox.Yes:
            return
        try:
            self.be.send_notification(self.judul.text(), self.isi.toPlainText(), self.penerima.currentData())
            push = getattr(self.be, "last_push_result", {}) or {}
            if push.get("skipped"):
                QMessageBox.information(self, "Pemberitahuan tersimpan",
                    "Pemberitahuan sudah tersimpan di Appwrite dan tetap dapat dibaca di aplikasi. "
                    "Push belum dikirim: " + str(push.get("reason") or "konfigurasi FCM belum tersedia."))
            else:
                QMessageBox.information(self, "Pemberitahuan tersimpan",
                    f"Pemberitahuan tersimpan. Push terkirim: {push.get('sent', 0)} perangkat; "
                    f"gagal: {push.get('failed', 0)} perangkat.")
        except Exception as exc:
            QMessageBox.warning(self, "Pemberitahuan", str(exc))
            return
        self.judul.clear()
        self.isi.clear()
        self.muat()

    def hapus(self):
        item = self.daftar.currentItem()
        if item is None:
            return
        if QMessageBox.question(self, "Hapus", "Hapus pemberitahuan ini?") != QMessageBox.Yes:
            return
        try:
            self.be.delete_notification(item.data(Qt.UserRole))
        except Exception as exc:
            QMessageBox.warning(self, "Pemberitahuan", str(exc))
        self.muat()
