"""Layar HR: divisi dan jadwal kerja karyawan aktif."""
from PySide6.QtWidgets import (QComboBox, QDialog, QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)
PILIHAN = (('Jam normal', 'normal'), ('Shift 1', 'shift1'), ('Shift 2', 'shift2'))

class JadwalDialog(QDialog):
    def __init__(self, employees, backend, parent=None):
        super().__init__(parent)
        self.be = backend
        self.setWindowTitle('Divisi & Jadwal Kerja'); self.resize(720, 460)
        try:
            from app_qt import STYLESHEET; self.setStyleSheet(STYLESHEET)
        except Exception: pass
        self.rows = sorted(((u, d) for u, d in employees.items() if d.get('status') == 'active'),
                           key=lambda x: str(x[1].get('name', '')).casefold())
        lay = QVBoxLayout(self)
        self.tb = QTableWidget(len(self.rows), 3)
        self.tb.setHorizontalHeaderLabels(['Nama', 'Divisi', 'Jadwal'])
        self.tb.horizontalHeader().setStretchLastSection(True)
        for i, (_, d) in enumerate(self.rows):
            nama = QTableWidgetItem(str(d.get('name', '')).title()); nama.setFlags(nama.flags() & ~nama.flags().ItemIsEditable)
            self.tb.setItem(i, 0, nama)
            self.tb.setCellWidget(i, 1, QLineEdit(d.get('division') or ''))
            cb = QComboBox()
            for teks, nilai in PILIHAN: cb.addItem(teks, nilai)
            cb.setCurrentIndex(max(cb.findData(d.get('jadwal') or 'normal'), 0))
            self.tb.setCellWidget(i, 2, cb)
        self.tb.setColumnWidth(0, 250); self.tb.setColumnWidth(1, 250)
        lay.addWidget(self.tb)
        b = QPushButton('Simpan perubahan'); b.clicked.connect(self.simpan); lay.addWidget(b)

    def simpan(self):
        n = 0
        try:
            for i, (uid, d) in enumerate(self.rows):
                div = self.tb.cellWidget(i, 1).text().strip(); j = self.tb.cellWidget(i, 2).currentData()
                if (div, j) != (d.get('division') or '', d.get('jadwal') or 'normal'):
                    self.be.set_schedule(uid, j, div); d.update(division=div, jadwal=j); n += 1
        except Exception as e:
            QMessageBox.critical(self, 'Gagal', str(e)); return
        QMessageBox.information(self, 'Tersimpan', f'{n} karyawan diperbarui.')
