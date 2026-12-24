"""Monitoring ringan Appwrite, Function API, Storage, dan konfigurasi FCM."""
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QMessageBox)


class _StatusWorker(QThread):
    completed = Signal(dict)

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend

    def run(self):
        try:
            self.completed.emit(self.backend.system_status())
        except Exception as exc:
            self.completed.emit({"checked_at": "", "items": [{
                "name": "Pemeriksaan", "status": "GAGAL", "detail": str(exc)[:180], "latency_ms": 0
            }]})


class StatusSistemDialog(QDialog):
    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.worker = None
        self.setWindowTitle("Status Sistem Belgindo Attend")
        self.resize(760, 430)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Pemeriksaan koneksi dilakukan langsung dari PC HR. Status FCM hanya memeriksa konfigurasi lokal; pengiriman nyata diuji saat notifikasi dikirim."))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Komponen", "Status", "Waktu respons", "Keterangan"])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 115)
        self.table.setColumnWidth(2, 110)
        layout.addWidget(self.table)
        self.checked = QLabel("Belum diperiksa")
        layout.addWidget(self.checked)
        buttons = QHBoxLayout()
        self.refresh_button = QPushButton("Periksa ulang")
        self.refresh_button.clicked.connect(self.refresh)
        close = QPushButton("Tutup")
        close.clicked.connect(self.accept)
        buttons.addWidget(self.refresh_button)
        buttons.addStretch()
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.refresh()

    def refresh(self):
        if self.worker is not None and self.worker.isRunning():
            return
        self.refresh_button.setEnabled(False)
        self.checked.setText("Sedang memeriksa layanan...")
        self.worker = _StatusWorker(self.backend, self)
        self.worker.completed.connect(self.show_result)
        self.worker.start()

    def show_result(self, result):
        items = result.get("items") or []
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            values = [item.get("name", ""), item.get("status", ""),
                      f"{item.get('latency_ms', 0)} ms", item.get("detail", "")]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if col == 1:
                    cell.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, col, cell)
        self.checked.setText("Pemeriksaan terakhir: " + (result.get("checked_at") or "tidak tersedia"))
        self.refresh_button.setEnabled(True)

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            event.ignore()
            QMessageBox.information(self, "Pemeriksaan berlangsung",
                                     "Tunggu sampai pemeriksaan selesai sebelum menutup jendela.")
            return
        super().closeEvent(event)
