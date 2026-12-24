from __future__ import annotations

import datetime as dt
import os
import re
import sys
import tempfile
import webbrowser
from urllib.parse import urlparse

from PySide6.QtCore import Qt, QTimer, QDate, QTime
from PySide6.QtGui import QIcon, QAction, QColor, QCursor, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QCheckBox,
    QDialog,
    QDateEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

import config
from backend_appwrite import AppwriteBackend as Backend, SetupError
from logic import WIB, entry_flags, hhmm, late_minutes, whatsapp_invite_url, calculate_employee_leave_balance

NAVY = "#102A43"
TEAL = "#168C83"
INK = "#243B53"
MUTED = "#627D98"
PAPER = "#F7F5F0"
WHITE = "#FFFFFF"
LINE = "#E3E8EE"
AMBER = "#8A5A00"
RED = "#B22222"

# Dikurangi 20% dari 1280x820 -> 1024x656
BASE_W = int(1280 * 0.8)
BASE_H = int(820 * 0.8)

STYLESHEET = f"""
QMainWindow, QWidget#bg {{
    background-color: {PAPER};
    color: {INK};
    font-family: 'Segoe UI';
    font-size: 9pt;
}}
QMenuBar {{
    background-color: #EEF2F6;
    color: {INK};
    border-bottom: 1px solid {LINE};
    padding: 2px 6px;
    font-size: 8.5pt;
}}
QMenuBar::item {{
    padding: 5px 10px;
    border-radius: 4px;
}}
QMenuBar::item:selected {{
    background-color: #DCE6EE;
    color: {NAVY};
}}
QMenu {{
    background-color: {WHITE};
    color: {INK};
    border: 1px solid #CBD5E1;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 18px;
    border-radius: 4px;
    font-size: 8.5pt;
}}
QMenu::item:selected {{
    background-color: #E6F4F2;
    color: {NAVY};
}}
QMenu::separator {{
    height: 1px;
    background-color: {LINE};
    margin: 4px 6px;
}}
QWidget#header {{
    background-color: {NAVY};
}}
QLabel#headerBadge {{
    background-color: {TEAL};
    color: {WHITE};
    font-size: 14pt;
    font-weight: bold;
    border-radius: 6px;
}}
QLabel#headerTitle {{
    color: {WHITE};
    font-size: 15pt;
    font-weight: bold;
}}
QLabel#eyebrow {{
    color: {TEAL};
    font-size: 7.5pt;
    font-weight: bold;
}}
QLabel#pageTitle {{
    color: {NAVY};
    font-size: 16pt;
    font-weight: bold;
}}
QLabel#pageDesc, QLabel#muted {{
    color: {MUTED};
    font-size: 8.5pt;
}}
QLabel#panelTitle {{
    color: {NAVY};
    font-size: 10.5pt;
    font-weight: bold;
}}
QLabel#cardTitleLink {{
    color: {TEAL};
    font-size: 8.5pt;
    font-weight: bold;
    text-decoration: underline;
}}
QLabel#cardValue {{
    color: {NAVY};
    font-size: 20pt;
    font-weight: bold;
}}
QLabel#cardHintLink {{
    color: {TEAL};
    font-size: 8pt;
    font-weight: bold;
}}
QLabel#fieldLabel {{
    color: {MUTED};
    font-size: 8pt;
    font-weight: bold;
    padding-top: 2px;
}}
QLabel#historyBox {{
    background-color: #F4F8FA;
    border: 1px solid {LINE};
    border-radius: 5px;
    padding: 6px 8px;
    color: {INK};
    font-size: 8.5pt;
}}
QLabel#warningLabel {{
    color: {AMBER};
    font-size: 8.5pt;
    font-weight: bold;
}}
QLabel#successLabel {{
    color: {TEAL};
    font-size: 8.5pt;
    font-weight: bold;
}}
QFrame#panel {{
    background-color: {WHITE};
    border: 1px solid {LINE};
    border-radius: 6px;
}}
QFrame#clickableCard {{
    background-color: {WHITE};
    border: 1px solid #99D5CF;
    border-radius: 6px;
}}
QFrame#clickableCard:hover {{
    background-color: #F0FAF8;
    border: 1px solid {TEAL};
}}
QPushButton {{
    background-color: {TEAL};
    color: {WHITE};
    border: none;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 8.5pt;
    font-weight: bold;
}}
QPushButton:hover {{
    background-color: #12736B;
}}
QPushButton[role="navy"] {{
    background-color: {NAVY};
}}
QPushButton[role="navy"]:hover {{
    background-color: #1B3F63;
}}
QPushButton[role="amber"] {{
    background-color: {AMBER};
}}
QPushButton[role="amber"]:hover {{
    background-color: #6E4700;
}}
QPushButton[role="red"] {{
    background-color: {RED};
}}
QPushButton[role="red"]:hover {{
    background-color: #8F1A1A;
}}
QLineEdit, QComboBox {{
    background-color: {WHITE};
    color: {INK};
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 5px 9px;
    min-height: 24px;
    font-size: 9pt;
}}
QLineEdit:focus, QComboBox:focus {{
    border: 1px solid {TEAL};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QTabWidget::pane {{
    border: 1px solid {LINE};
    border-radius: 6px;
    background-color: {PAPER};
}}
QTabBar::tab {{
    background-color: #EAF0F4;
    color: {INK};
    font-size: 9pt;
    font-weight: bold;
    padding: 8px 14px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}}
QTabBar::tab:selected {{
    background-color: {WHITE};
    color: {TEAL};
}}
QTableWidget {{
    background-color: {WHITE};
    alternate-background-color: #FAFBFD;
    color: {INK};
    border: 1px solid {LINE};
    border-radius: 6px;
    gridline-color: {LINE};
    selection-background-color: #DDF1ED;
    selection-color: {NAVY};
}}
QHeaderView::section {{
    background-color: #EEF3F6;
    color: {INK};
    font-size: 8.5pt;
    font-weight: bold;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid {LINE};
    border-right: 1px solid #E2E8F0;
}}
QStatusBar {{
    background-color: {PAPER};
    color: {MUTED};
    font-size: 8.5pt;
}}
"""


def _parse_any_date(val: object) -> dt.date | None:
    """Parse tanggal dari string YYYY-MM-DD, DD-MM-YYYY, atau objek date/datetime."""
    if val is None or val == "":
        return None
    if isinstance(val, dt.datetime):
        return val.date()
    if isinstance(val, dt.date):
        return val
    s = str(val).strip()
    if not s:
        return None
    head = s[:10]
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(head, fmt).date()
        except ValueError:
            continue
    return None


def _age_years(val: object) -> str:
    """Umur kalender berdasarkan tanggal lahir dan tanggal hari ini."""
    born = _parse_any_date(val)
    if not born:
        return "—"
    today = dt.date.today()
    if born > today:
        return "—"
    return str(today.year - born.year - ((today.month, today.day) < (born.month, born.day)))


def _fmt_date_id(val: object) -> str:
    """Format tanggal atau tanggal lahir menjadi dd-mm-yyyy ala Indonesia."""
    if val is None or str(val).strip() in ("", "—"):
        return "—"
    parsed = _parse_any_date(val)
    if parsed:
        return parsed.strftime("%d-%m-%Y")
    return str(val).strip()


def _to_backend_iso_date(text: str) -> str:
    """Ubah input tanggal dd-mm-yyyy (atau yyyy-mm-dd) menjadi yyyy-mm-dd untuk query backend."""
    raw = text.strip()
    parsed = _parse_any_date(raw)
    return parsed.isoformat() if parsed else raw


def _make_btn(text: str, slot, role: str | None = None) -> QPushButton:
    btn = QPushButton(text)
    if role:
        btn.setProperty("role", role)
    btn.clicked.connect(slot)
    return btn


def _make_panel(title: str = "", subtitle: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame(objectName="panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(6)
    if title:
        lbl = QLabel(title, objectName="panelTitle")
        layout.addWidget(lbl)
    if subtitle:
        sub = QLabel(subtitle, objectName="pageDesc")
        sub.setWordWrap(True)
        layout.addWidget(sub)
    return frame, layout


def _make_table(
    headers: list[tuple[str, str, int]],
    stretch_last: bool = True,
    sortable: bool = True,
) -> QTableWidget:
    tv = QTableWidget(0, len(headers))
    tv.setHorizontalHeaderLabels([h[1] for h in headers])
    tv.setSelectionBehavior(QTableWidget.SelectRows)
    tv.setSelectionMode(QTableWidget.SingleSelection)
    tv.setEditTriggers(QTableWidget.NoEditTriggers)
    tv.setAlternatingRowColors(True)
    tv.setTextElideMode(Qt.ElideNone)
    tv.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    tv.setSortingEnabled(sortable)
    tv.verticalHeader().setVisible(False)
    tv.verticalHeader().setDefaultSectionSize(28)
    header = tv.horizontalHeader()
    header.setStretchLastSection(stretch_last)
    header.setMinimumSectionSize(55)
    header.setSectionsClickable(sortable)
    for idx, (_, _, width) in enumerate(headers):
        header.setSectionResizeMode(idx, QHeaderView.Interactive)
        tv.setColumnWidth(idx, width)
    return tv


def _set_row(tv: QTableWidget, row_idx: int, values: list[object], row_id: str | None = None) -> None:
    was_sorting = tv.isSortingEnabled()
    if was_sorting:
        tv.setSortingEnabled(False)
    tv.insertRow(row_idx)
    for col_idx, val in enumerate(values):
        item = QTableWidgetItem()
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            item.setData(Qt.DisplayRole, val)
        else:
            item.setData(Qt.DisplayRole, "" if val is None else str(val))
        if col_idx == 0 and row_id is not None:
            item.setData(Qt.UserRole, row_id)
        tv.setItem(row_idx, col_idx, item)
    if was_sorting:
        tv.setSortingEnabled(True)


def _selected_id(tv: QTableWidget) -> str | None:
    rows = tv.selectionModel().selectedRows()
    if not rows:
        return None
    item = tv.item(rows[0].row(), 0)
    return item.data(Qt.UserRole) if item else None


def _get_job_section(emp: dict) -> str:
    """Ambil keterangan posisi pekerjaan / bagian (mis. bagian dari operator), dengan fallback aman."""
    for key in ("workArea", "jobSection", "subPosition", "section", "department"):
        val = emp.get(key)
        if val:
            return str(val).strip()
    return ""


class ClickableCard(QFrame):
    def __init__(self, on_click, parent=None) -> None:
        super().__init__(parent, objectName="clickableCard")
        self._on_click = on_click
        self.setCursor(QCursor(Qt.PointingHandCursor))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and callable(self._on_click):
            self._on_click()
        super().mousePressEvent(event)


class DashboardDetailDialog(QDialog):
    """Jendela daftar rincian untuk setiap indikator kartu pada dashboard."""

    def __init__(
        self,
        title: str,
        description: str,
        columns: list[tuple[str, str, int]],
        rows: list[list[object]],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(820, 460)
        self.setMinimumSize(640, 340)
        self.setStyleSheet(STYLESHEET)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(6)

        root.addWidget(QLabel(title, objectName="pageTitle"))
        root.addWidget(QLabel(description, objectName="pageDesc"))

        panel, p_layout = _make_panel()
        self.tv = _make_table(columns, sortable=True)
        for idx, row_vals in enumerate(rows):
            _set_row(self.tv, idx, row_vals)
        p_layout.addWidget(self.tv)

        if not rows:
            p_layout.addWidget(QLabel("Tidak ada data pada kategori ini.", objectName="muted"))

        root.addWidget(panel, stretch=1)

        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(_make_btn("Tutup", self.accept, role="navy"))
        root.addLayout(footer)


class PermissionApprovalsDialog(QDialog):
    """Jendela persetujuan izin yang dibuka dari indikator dashboard."""

    def __init__(self, rows: list[tuple[str, list[object]]], on_review, parent=None) -> None:
        super().__init__(parent)
        self._on_review = on_review
        self.setWindowTitle("Portal HR")
        self.resize(900, 480)
        self.setMinimumSize(680, 360)
        self.setStyleSheet(STYLESHEET)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(7)
        root.addWidget(QLabel("Persetujuan Izin", objectName="pageTitle"))
        root.addWidget(QLabel("Pengajuan datang terlambat, tidak masuk, dan cuti yang menunggu keputusan HR.", objectName="pageDesc"))
        panel, body = _make_panel("Daftar pengajuan menunggu persetujuan")
        self.tv = _make_table([
            ("tanggal", "Tanggal", 120), ("nama", "Nama karyawan", 175),
            ("jenis", "Jenis izin", 145), ("alasan", "Alasan / waktu", 330),
            ("status", "Status", 110)
        ], sortable=True)
        self._keys = []
        for key, values in rows:
            idx = self.tv.rowCount()
            _set_row(self.tv, idx, values, row_id=key)
            self._keys.append(key)
        body.addWidget(self.tv)
        if not rows:
            body.addWidget(QLabel("Tidak ada pengajuan izin yang menunggu persetujuan.", objectName="muted"))
        root.addWidget(panel, stretch=1)
        actions = QHBoxLayout()
        actions.addWidget(_make_btn("Tolak", lambda: self._review("rejected"), role="red"))
        actions.addWidget(_make_btn("Setujui", lambda: self._review("approved")))
        actions.addStretch()
        actions.addWidget(_make_btn("Tutup", self.accept, role="navy"))
        root.addLayout(actions)

    def _review(self, status: str) -> None:
        key = _selected_id(self.tv)
        if not key:
            QMessageBox.information(self, "Persetujuan izin", "Pilih pengajuan terlebih dahulu.")
            return
        self._on_review(key, status)


class IndonesiaCalendarDialog(QDialog):
    """Kalender bulanan: tanggal merah (libur nasional, Minggu) dan cuti bersama."""
    BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
             "September", "Oktober", "November", "Desember"]
    HARI = ["Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab"]
    MERAH, AMBER, ABU, TEKS = QColor("#C62828"), QColor("#D97706"), QColor("#B8C0CC"), QColor("#1F2937")

    def __init__(self, backend: Backend, parent=None) -> None:
        super().__init__(parent)
        self.be = backend
        self.setWindowTitle("Kalender Nasional")
        self.setStyleSheet(STYLESHEET)
        self.setFixedWidth(440)
        hari_ini = QDate.currentDate()
        self.bulan = QDate(hari_ini.year(), hari_ini.month(), 1)
        self.pilih = hari_ini
        self._tahun: dict[int, dict[str, list]] = {}
        try:
            if not self.be.holidays(2027):
                self.be.import_official_holidays_2027()
        except Exception as exc:
            QMessageBox.warning(self, "Kalender", f"Data kalender belum dapat disinkronkan: {exc}")
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        nav = QHBoxLayout()
        nav.addWidget(_make_btn("◀", lambda: self.geser(-1), role="navy"))
        self.judul = QLabel(objectName="pageTitle")
        self.judul.setAlignment(Qt.AlignCenter)
        nav.addWidget(self.judul, 1)
        nav.addWidget(_make_btn("▶", lambda: self.geser(1), role="navy"))
        root.addLayout(nav)
        self.grid = QTableWidget(6, 7)
        self.grid.setHorizontalHeaderLabels(self.HARI)
        self.grid.verticalHeader().setVisible(False)
        self.grid.verticalHeader().setDefaultSectionSize(40)
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.grid.setEditTriggers(QTableWidget.NoEditTriggers)
        self.grid.setSelectionMode(QTableWidget.NoSelection)
        self.grid.setFocusPolicy(Qt.NoFocus)
        self.grid.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.grid.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.grid.setFixedHeight(6 * 40 + 40)
        self.grid.cellClicked.connect(self.klik)
        root.addWidget(self.grid)
        legenda = QLabel("<span style='color:#C62828'>■</span> Libur nasional / Minggu &nbsp;&nbsp;"
                         "<span style='color:#D97706'>■</span> Cuti bersama")
        legenda.setTextFormat(Qt.RichText)
        root.addWidget(legenda)
        self.info = QLabel()
        self.info.setTextFormat(Qt.RichText)
        self.info.setWordWrap(True)
        root.addWidget(self.info)
        self.daftar = QLabel(objectName="pageDesc")
        self.daftar.setTextFormat(Qt.RichText)
        self.daftar.setWordWrap(True)
        root.addWidget(self.daftar)
        aksi = QHBoxLayout()
        aksi.addWidget(_make_btn("Tambah", self.tambah))
        aksi.addWidget(_make_btn("Ubah", self.ubah))
        aksi.addWidget(_make_btn("Hapus", self.hapus, role="red"))
        aksi.addStretch()
        aksi.addWidget(_make_btn("Impor 2027", self.import_2027))
        aksi.addWidget(_make_btn("Tutup", self.accept, role="navy"))
        root.addLayout(aksi)
        self.render()

    # ---- data ----
    def _libur(self, tahun: int) -> dict:
        if tahun not in self._tahun:
            peta: dict[str, list] = {}
            try:
                for r in self.be.holidays(tahun):
                    peta.setdefault(str(r.get("date", "")), []).append(r)
            except Exception as exc:
                QMessageBox.critical(self, "Kalender", f"Gagal memuat kalender: {exc}")
                return {}
            self._tahun[tahun] = peta
        return self._tahun[tahun]

    def _baris(self, d: QDate) -> list:
        return self._libur(d.year()).get(d.toString("yyyy-MM-dd"), [])

    # ---- tampilan ----
    def render(self) -> None:
        awal, hari_ini = self.bulan, QDate.currentDate()
        self.judul.setText(f"{self.BULAN[awal.month() - 1]} {awal.year()}")
        mulai = awal.addDays(-(awal.dayOfWeek() % 7))  # kolom pertama = Minggu
        self.grid.blockSignals(True)
        for i in range(42):
            d = mulai.addDays(i)
            r, c = divmod(i, 7)
            baris = self._baris(d)
            item = QTableWidgetItem(str(d.day()))
            item.setTextAlignment(Qt.AlignCenter)
            item.setData(Qt.UserRole, d.toString("yyyy-MM-dd"))
            if d.month() != awal.month():
                warna = self.ABU
            elif any(x.get("type") == "national" for x in baris) or c == 0:
                warna = self.MERAH
            elif baris:
                warna = self.AMBER
            else:
                warna = self.TEKS
            item.setForeground(warna)
            huruf = item.font()
            huruf.setBold(bool(baris) or d == hari_ini)
            item.setFont(huruf)
            if d == self.pilih:
                item.setBackground(QColor("#CDEBEE"))
            elif d == hari_ini:
                item.setBackground(QColor("#E8F0FE"))
            if baris:
                item.setToolTip("\n".join(str(x.get("name", "")) for x in baris))
            self.grid.setItem(r, c, item)
        self.grid.blockSignals(False)
        self.detail()

    def detail(self) -> None:
        from html import escape
        jenis = lambda x: "Cuti bersama" if x.get("type") == "joint_leave" else "Libur nasional"
        tgl = f"{self.pilih.day()} {self.BULAN[self.pilih.month() - 1]} {self.pilih.year()}"
        baris = self._baris(self.pilih)
        if baris:
            isi = "<br>".join(f"{escape(str(x.get('name', '')))} — {jenis(x)}" for x in baris)
        elif self.pilih.dayOfWeek() == 7:
            isi = "Hari Minggu"
        else:
            isi = "Bukan tanggal merah"
        self.info.setText(f"<b>{tgl}</b><br>{isi}")
        bln = self.bulan.toString("yyyy-MM")
        peta = self._libur(self.bulan.year())
        daftar = [f"{int(k[8:])} {self.BULAN[self.bulan.month() - 1][:3]}: {escape(str(x.get('name', '')))}"
                  f"{' (cuti bersama)' if x.get('type') == 'joint_leave' else ''}"
                  for k in sorted(peta) if k.startswith(bln) for x in peta[k]]
        self.daftar.setText("Bulan ini:<br>" + "<br>".join(daftar) if daftar else "Tidak ada tanggal merah bulan ini.")

    def klik(self, r: int, c: int) -> None:
        item = self.grid.item(r, c)
        if not item:
            return
        self.pilih = QDate.fromString(item.data(Qt.UserRole), "yyyy-MM-dd")
        if (self.pilih.year(), self.pilih.month()) != (self.bulan.year(), self.bulan.month()):
            self.bulan = QDate(self.pilih.year(), self.pilih.month(), 1)
            self.render()
        else:
            self.detail()

    def geser(self, n: int) -> None:
        self.bulan = self.bulan.addMonths(n)
        self.pilih = QDate(self.bulan.year(), self.bulan.month(), min(self.pilih.day(), self.bulan.daysInMonth()))
        self.render()

    # ---- kelola data ----
    def _pilih_baris(self, kata: str):
        baris = self._baris(self.pilih)
        if not baris:
            QMessageBox.information(self, "Kalender", f"Tidak ada data pada tanggal ini yang dapat {kata}.")
            return None
        if len(baris) == 1:
            return baris[0]
        nama = [f"{x.get('name', '')} ({'cuti bersama' if x.get('type') == 'joint_leave' else 'nasional'})" for x in baris]
        pilihan, ok = QInputDialog.getItem(self, "Kalender", "Pilih data:", nama, 0, False)
        return baris[nama.index(pilihan)] if ok else None

    def _form(self, existing=None) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Data Kalender")
        dlg.setStyleSheet(STYLESHEET)
        dlg.resize(400, 210)
        form = QVBoxLayout(dlg)
        form.addWidget(QLabel("Tanggal"))
        tanggal = QDateEdit()
        tanggal.setCalendarPopup(True)
        tanggal.setDisplayFormat("yyyy-MM-dd")
        tanggal.setDate(QDate.fromString(str(existing["date"]), "yyyy-MM-dd") if existing else self.pilih)
        form.addWidget(tanggal)
        form.addWidget(QLabel("Jenis"))
        jenis = QComboBox()
        jenis.addItem("Hari Libur Nasional", "national")
        jenis.addItem("Cuti Bersama", "joint_leave")
        if existing:
            jenis.setCurrentIndex(max(0, jenis.findData(existing.get("type"))))
        form.addWidget(jenis)
        form.addWidget(QLabel("Nama / Keterangan"))
        nama = QLineEdit(str(existing.get("name", "")) if existing else "")
        nama.setPlaceholderText("Contoh: Hari Kemerdekaan RI")
        form.addWidget(nama)
        tombol = QHBoxLayout()
        tombol.addStretch()
        tombol.addWidget(_make_btn("Simpan", dlg.accept))
        tombol.addWidget(_make_btn("Batal", dlg.reject, role="navy"))
        form.addLayout(tombol)
        if dlg.exec() != QDialog.Accepted:
            return
        try:
            baru = self.be.save_holiday(tanggal.date().toString("yyyy-MM-dd"), nama.text(), jenis.currentData(), "Manual HR")
            if existing and existing.get("_id") != baru:
                self.be.delete_holiday(existing["_id"])
        except Exception as exc:
            QMessageBox.warning(self, "Kalender", str(exc))
            return
        self._muat_ulang(tanggal.date())

    def _muat_ulang(self, tanggal: QDate) -> None:
        self._tahun.clear()
        self.pilih = tanggal
        self.bulan = QDate(tanggal.year(), tanggal.month(), 1)
        self.render()

    def tambah(self) -> None:
        self._form()

    def ubah(self) -> None:
        baris = self._pilih_baris("diubah")
        if baris:
            self._form(baris)

    def hapus(self) -> None:
        baris = self._pilih_baris("dihapus")
        if baris and QMessageBox.question(self, "Hapus tanggal", f"Hapus “{baris.get('name', '')}”?") == QMessageBox.Yes:
            try:
                self.be.delete_holiday(baris["_id"])
            except Exception as exc:
                QMessageBox.warning(self, "Kalender", str(exc))
                return
            self._muat_ulang(self.pilih)

    def import_2027(self) -> None:
        if QMessageBox.question(self, "Impor kalender 2027", "Impor hari libur nasional dan cuti bersama resmi 2027 (SKB 3 Menteri)? Data pada tanggal dan jenis yang sama akan diperbarui.") != QMessageBox.Yes:
            return
        try:
            jumlah = self.be.import_official_holidays_2027()
        except Exception as exc:
            QMessageBox.critical(self, "Kalender", f"Impor gagal: {exc}")
            return
        self._muat_ulang(self.pilih)
        QMessageBox.information(self, "Kalender", f"Berhasil mengimpor {jumlah} tanggal.")


class PhotoDialog(QDialog):
    def __init__(self, image_bytes: bytes, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setStyleSheet(f"background-color: {WHITE};")
        layout = QVBoxLayout(self)
        lbl = QLabel()
        lbl.setAlignment(Qt.AlignCenter)
        pix = QPixmap()
        pix.loadFromData(image_bytes)
        if pix.isNull():
            lbl.setText("Format gambar tidak dapat ditampilkan.")
        else:
            lbl.setPixmap(pix.scaled(520, 640, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(lbl)


class EmployeeDetailDialog(QDialog):
    def __init__(self, uid: str, emp: dict, backend: Backend, history_summary: str = "", on_changed=None, parent=None) -> None:
        super().__init__(parent)
        self.uid = uid
        self.emp = emp
        self.be = backend
        self.on_changed = on_changed
        self._dialogs: list[QDialog] = []

        self.setWindowTitle(f"Detail Karyawan — {emp.get('name', '')}")
        self.resize(700, 620)
        self.setMinimumSize(580, 480)
        self.setStyleSheet(STYLESHEET)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        root.addWidget(QLabel(str(emp.get("name") or "Detail Karyawan"), objectName="pageTitle"))
        root.addWidget(QLabel(str(emp.get("email") or ""), objectName="pageDesc"))

        if history_summary:
            hist_lbl = QLabel(history_summary, objectName="historyBox")
            hist_lbl.setWordWrap(True)
            root.addWidget(hist_lbl)

        panel, p_layout = _make_panel()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body.setStyleSheet(f"background-color: {WHITE};")
        grid = QGridLayout(body)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setVerticalSpacing(7)
        grid.setHorizontalSpacing(14)

        fields = [
            ("NIK", "nik"),
            ("Nama lengkap", "name"),
            ("Email Google", "email"),
            ("Nomor telepon / WhatsApp", "phone"),
            ("Tempat lahir", "birthPlace"),
            ("Tanggal lahir", "_birthDate"),
            ("Umur", "_age"),
            ("Jenis kelamin", "gender"),
            ("Alamat", "address"),
            ("Agama", "religion"),
            ("Pendidikan terakhir", "_education"),
            ("Riwayat pengalaman kerja", "_workHistory"),
            ("Persetujuan data lamaran", "_registrationConsent"),
            ("Jabatan perusahaan", "position"),
            ("Posisi pekerjaan", "_jobSection"),
            ("Jadwal interview", "_interviewAt"),
            ("Catatan / lokasi interview", "interviewNote"),
            ("Konfirmasi kehadiran interview", "interviewResponse"),
            ("Status karyawan", "status"),
            ("ID Karyawan", "employeeId"),
            ("Jam kerja", "workRange"),
            ("ID perangkat", "deviceId"),
        ]
        for row_i, (label, key) in enumerate(fields):
            k_lbl = QLabel(label, objectName="fieldLabel")
            k_lbl.setMinimumWidth(155)
            if key == "workRange":
                val = f"{emp.get('workStart', '')} – {emp.get('workEnd', '')}".strip(" –")
            elif key == "_birthDate":
                val = _fmt_date_id(emp.get("birthDate"))
            elif key == "_age":
                val = f"{_age_years(emp.get('birthDate'))} tahun" if _age_years(emp.get("birthDate")) != "—" else "—"
            elif key == "_jobSection":
                val = _get_job_section(emp) or "—"
            elif key == "_education":
                education = emp.get("education") or {}
                if isinstance(education, dict):
                    val = " · ".join(str(education.get(k) or "") for k in ("level", "schoolName", "schoolCity", "graduationYear") if education.get(k)) or "—"
                else:
                    val = "—"
            elif key == "_workHistory":
                work_rows = emp.get("workHistory") or []
                if isinstance(work_rows, list) and work_rows:
                    val = "\n\n".join(
                        f"{i}. {w.get('company') or '—'} | {w.get('position') or '—'}\n"
                        f"Lama bekerja: {w.get('duration') or '—'} | Tahun keluar: {w.get('exitYear') or '—'}\n"
                        f"Alasan keluar: {w.get('reason') or '—'}"
                        for i, w in enumerate(work_rows, 1) if isinstance(w, dict)
                    ) or "Belum ada pengalaman kerja"
                else:
                    val = "Belum ada pengalaman kerja"
            elif key == "_registrationConsent":
                val = "Disetujui" if emp.get("registrationConsent") else "Belum tercatat"
            elif key == "_interviewAt":
                stamp = emp.get("interviewAt")
                if hasattr(stamp, "to_datetime"):
                    stamp = stamp.to_datetime()
                if isinstance(stamp, dt.datetime):
                    if stamp.tzinfo is None:
                        stamp = stamp.replace(tzinfo=dt.timezone.utc)
                    val = stamp.astimezone(WIB).strftime("%A, %d-%m-%Y %H:%M WIB")
                else:
                    val = "—"
            else:
                val = str(emp.get(key) or "—")
            v_lbl = QLabel(val)
            v_lbl.setWordWrap(True)
            grid.addWidget(k_lbl, row_i, 0, Qt.AlignTop)
            grid.addWidget(v_lbl, row_i, 1, Qt.AlignTop)

        scroll.setWidget(body)
        p_layout.addWidget(scroll)
        root.addWidget(panel, stretch=1)

        btn_row = QHBoxLayout()
        status = str(emp.get("status") or "")
        if status == "pending":
            btn_row.addWidget(_make_btn("Terima & jadwalkan wawancara", self._schedule_interview))
            btn_row.addWidget(_make_btn("Tolak & hapus data", self._reject_applicant, role="red"))
        elif status == "invited":
            if emp.get("interviewResponse") == "cannot_attend":
                btn_row.addWidget(_make_btn("Jadwalkan ulang interview", self._schedule_interview))
            if emp.get("interviewResponse") == "attending":
                btn_row.addWidget(_make_btn("Buka pendaftaran wajah", self._open_face_enrollment))
            btn_row.addWidget(_make_btn("Kirim via WhatsApp", self._send_whatsapp, role="navy"))
        elif status == "face_ready":
            btn_row.addWidget(_make_btn("Tetapkan pekerjaan & aktifkan", self._activate_applicant, role="navy"))
        if status == "active":
            if not emp.get("employeeId"):
                btn_row.addWidget(_make_btn("Buat ID Karyawan", self._create_employee_id, role="navy"))
        btn_row.addWidget(_make_btn("Lihat Foto KTP", self._open_ktp))
        btn_row.addWidget(_make_btn("Lihat Foto Wajah", self._open_face, role="navy"))
        btn_row.addStretch()
        btn_row.addWidget(_make_btn("Tutup", self.accept, role="navy"))
        root.addLayout(btn_row)

    def _create_employee_id(self) -> None:
        try:
            employee_id = self.be.create_employee_id(self.uid)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal membuat ID", str(exc))
            return
        self.emp["employeeId"] = employee_id
        QMessageBox.information(self, "ID Karyawan", f"ID karyawan berhasil dibuat:\n\n{employee_id}\n\nID ini tidak dapat digunakan ulang oleh karyawan lain.")
        self._notify_changed()
        self.accept()

    def _show_remote_photo(self, path: str | None, title: str) -> None:
        if not path:
            QMessageBox.information(self, "Foto", "Tidak ada foto.")
            return
        try:
            raw = self.be.photo(path)
        except Exception as exc:
            QMessageBox.warning(self, "Foto", f"Foto tidak tersedia (mungkin sudah dihapus otomatis).\n\n{exc}")
            return
        dlg = PhotoDialog(raw, title, self)
        self._dialogs.append(dlg)
        dlg.show()

    def _open_ktp(self) -> None:
        self._show_remote_photo(self.emp.get("ktpPhoto"), f"Foto KTP - {self.emp.get('name', '')}")

    def _open_face(self) -> None:
        path = self.emp.get("masterPhoto") or f"master/{self.uid}.jpg"
        self._show_remote_photo(path, f"Foto Wajah - {self.emp.get('name', '')}")

    def _notify_changed(self) -> None:
        if callable(self.on_changed):
            self.on_changed()

    def _schedule_interview(self) -> None:
        dialog = InterviewScheduleDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        interview_at, note = dialog.values()
        try:
            self.be.schedule_interview(self.uid, interview_at, note)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal menerima pendaftar", str(exc))
            return
        QMessageBox.information(self, "Undangan wawancara", "Pendaftar diterima dan jadwal wawancara tersimpan.")
        self._notify_changed()
        self.accept()

    def _reject_applicant(self) -> None:
        answer = QMessageBox.question(
            self, "Tolak pendaftaran",
            "Pendaftaran akan ditolak. Foto KTP dan foto wajah terkait di Appwrite Storage akan dihapus, "
            "seluruh data pendaftaran dihapus tanpa menyimpan salinan data pribadi. "
            "Pelamar dapat mendaftar kembali menggunakan akun yang sama. Lanjutkan?",
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.be.reject_applicant(self.uid)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal menolak pendaftar", str(exc))
            return
        self._notify_changed()
        self.accept()

    def _open_face_enrollment(self) -> None:
        try:
            until = self.be.open_face_enrollment(self.uid)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal membuka pendaftaran wajah", str(exc))
            return
        QMessageBox.information(
            self, "Pendaftaran wajah dibuka",
            f"Akses pendaftaran wajah aktif sampai {until.astimezone(WIB):%d-%m-%Y %H:%M} WIB (2 jam).",
        )
        self._notify_changed()

    def _send_whatsapp(self) -> None:
        try:
            url = whatsapp_invite_url(self.emp.get("phone"), self.emp.get("interviewAt"), self.emp.get("interviewNote"))
            if urlparse(url).scheme != "https":
                raise ValueError("Tautan WhatsApp tidak valid.")
            webbrowser.open(url)
        except Exception as exc:
            QMessageBox.warning(self, "WhatsApp", str(exc))

    def _activate_applicant(self) -> None:
        dialog = ApplicantActivationDialog(self.emp, self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.be.activate_applicant(self.uid, *dialog.values())
        except Exception as exc:
            QMessageBox.critical(self, "Gagal mengaktifkan karyawan", str(exc))
            return
        self._notify_changed()
        self.accept()


class InterviewScheduleDialog(QDialog):
    """Separate date, time and place/note inputs for accepting an applicant."""
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Jadwalkan wawancara")
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Pilih tanggal, waktu, dan lokasi/catatan wawancara."))
        form = QGridLayout()
        form.addWidget(QLabel("Tanggal"), 0, 0)
        self.date_edit = QDateEdit(QDate.currentDate().addDays(1))
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd-MM-yyyy")
        form.addWidget(self.date_edit, 0, 1)
        form.addWidget(QLabel("Waktu"), 1, 0)
        # Kotak teks biasa: kursor tidak melompat antarbagian seperti pada QTimeEdit.
        self.time_edit = QLineEdit("09:00")
        self.time_edit.setPlaceholderText("Contoh: 09:30, 9.30, atau 0930")
        form.addWidget(self.time_edit, 1, 1)
        form.addWidget(QLabel("Lokasi / catatan"), 2, 0, Qt.AlignTop)
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Alamat lokasi atau catatan untuk kandidat")
        form.addWidget(self.note_edit, 2, 1)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(_make_btn("Batal", self.reject, role="navy"))
        buttons.addWidget(_make_btn("Simpan jadwal", self.accept))
        layout.addLayout(buttons)

    def _jam(self):
        m = re.fullmatch(r"\s*([01]?\d|2[0-3])[:.]?([0-5]\d)\s*", self.time_edit.text())
        return (int(m.group(1)), int(m.group(2))) if m else None

    def accept(self) -> None:
        jam = self._jam()
        if jam is None:
            QMessageBox.warning(self, "Waktu", "Format jam tidak valid. Contoh: 09:30")
            self.time_edit.setFocus()
            self.time_edit.selectAll()
            return
        self.time_edit.setText("%02d:%02d" % jam)
        super().accept()

    def values(self):
        date = self.date_edit.date()
        jam, menit = self._jam()
        interview_at = dt.datetime(date.year(), date.month(), date.day(), jam, menit, tzinfo=WIB)
        return interview_at, self.note_edit.text().strip()


class ApplicantActivationDialog(QDialog):
    """Required position and hours before activating a face-ready applicant."""
    def __init__(self, emp: dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Tetapkan pekerjaan dan jam kerja")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Karyawan baru aktif untuk absensi setelah aktivasi ini."))
        form = QGridLayout()
        self.position = QLineEdit(str(emp.get("position") or ""))
        self.position.setPlaceholderText("Jabatan, mis. Operator")
        self.work_area = QLineEdit(_get_job_section(emp))
        self.work_area.setPlaceholderText("Opsional, mis. Packing")
        self.work_start = QTimeEdit(QTime.fromString(str(emp.get("workStart") or config.WORK_START), "HH:mm"))
        self.work_start.setDisplayFormat("HH:mm")
        self.work_end = QTimeEdit(QTime.fromString(str(emp.get("workEnd") or config.WORK_END), "HH:mm"))
        self.work_end.setDisplayFormat("HH:mm")
        for row, (label, widget) in enumerate((("Jabatan", self.position), ("Bagian / unit (opsional)", self.work_area), ("Jam masuk", self.work_start), ("Jam pulang", self.work_end))):
            form.addWidget(QLabel(label), row, 0)
            form.addWidget(widget, row, 1)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(_make_btn("Batal", self.reject, role="navy"))
        buttons.addWidget(_make_btn("Aktifkan", self.accept))
        layout.addLayout(buttons)

    def values(self):
        return (
            self.position.text().strip(), self.work_area.text().strip(),
            self.work_start.time().toString("HH:mm"), self.work_end.time().toString("HH:mm"),
        )


class PermanentEmployeesDialog(QDialog):
    def __init__(self, employees: dict, backend: Backend, history_provider=None, parent=None) -> None:
        super().__init__(parent)
        self.employees = employees
        self.be = backend
        self.history_provider = history_provider
        self.setWindowTitle("Daftar Karyawan Tetap")
        self.resize(840, 500)
        self.setMinimumSize(680, 380)
        self.setStyleSheet(STYLESHEET)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(6)

        root.addWidget(QLabel("Daftar Karyawan Tetap", objectName="pageTitle"))
        root.addWidget(QLabel("Klik dua kali baris karyawan untuk melihat seluruh data pendaftaran.", objectName="pageDesc"))

        panel, p_layout = _make_panel()
        cols = [
            ("nama", "Nama", 180),
            ("email", "Email", 210),
            ("jabatan", "Jabatan", 130),
            ("posisi", "Posisi Pekerjaan", 140),
            ("telepon", "Telepon", 120),
            ("status", "Status", 80),
        ]
        self.tv = _make_table(cols)
        self.tv.cellDoubleClicked.connect(self._open_selected)
        p_layout.addWidget(self.tv)

        active = [(uid, e) for uid, e in self.employees.items() if e.get("status") == "active"]
        for row_i, (uid, e) in enumerate(sorted(active, key=lambda x: str(x[1].get("name", "")).casefold())):
            _set_row(
                self.tv,
                row_i,
                [
                    e.get("name", ""),
                    e.get("email", ""),
                    e.get("position", ""),
                    _get_job_section(e) or "—",
                    e.get("phone", ""),
                    e.get("status", ""),
                ],
                row_id=uid,
            )

        if not active:
            p_layout.addWidget(QLabel("Belum ada karyawan tetap yang aktif.", objectName="muted"))

        root.addWidget(panel, stretch=1)

    def _open_selected(self, row: int, _col: int) -> None:
        item = self.tv.item(row, 0)
        uid = item.data(Qt.UserRole) if item else None
        if uid and uid in self.employees:
            hist = self.history_provider(uid) if callable(self.history_provider) else ""
            EmployeeDetailDialog(uid, self.employees[uid], self.be, history_summary=hist, parent=self).exec()


class PendingApplicantsDialog(QDialog):
    """Applicant lifecycle list; transitions are available only in the detail view."""

    def __init__(self, employees: dict, backend: Backend, on_changed=None, history_provider=None, parent=None) -> None:
        super().__init__(parent)
        self.employees = employees
        self.be = backend
        self.on_changed = on_changed
        self.history_provider = history_provider
        self.setWindowTitle("Pendaftaran Karyawan")
        self.resize(840, 480)
        self.setMinimumSize(680, 360)
        self.setStyleSheet(STYLESHEET)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(6)

        root.addWidget(QLabel("Pendaftaran Karyawan", objectName="pageTitle"))
        root.addWidget(
            QLabel(
                "Kelola tahapan pending → invited → face_ready → active. Klik dua kali untuk tindakan yang sesuai status.",
                objectName="pageDesc",
            )
        )

        panel, p_layout = _make_panel()
        cols = [
            ("nama", "Nama", 180),
            ("email", "Email", 210),
            ("jabatan", "Jabatan", 130),
            ("posisi", "Posisi Pekerjaan", 140),
            ("telepon", "Telepon", 120),
            ("status", "Status", 90),
        ]
        self.tv = _make_table(cols)
        self.tv.cellDoubleClicked.connect(self._open_selected)
        p_layout.addWidget(self.tv)
        self.empty_lbl = QLabel("Tidak ada pendaftar dalam proses.", objectName="muted")
        p_layout.addWidget(self.empty_lbl)
        root.addWidget(panel, stretch=1)
        self._populate()

    def _populate(self) -> None:
        self.tv.setRowCount(0)
        applicants = [(uid, e) for uid, e in self.employees.items() if e.get("status") in ("pending", "invited", "face_ready")]
        self.empty_lbl.setVisible(not applicants)
        for row_i, (uid, e) in enumerate(sorted(applicants, key=lambda x: str(x[1].get("name", "")).casefold())):
            _set_row(
                self.tv,
                row_i,
                [
                    e.get("name", ""),
                    e.get("email", ""),
                    e.get("position") or "(belum diisi)",
                    _get_job_section(e) or "—",
                    e.get("phone", ""),
                    e.get("status", "pending"),
                ],
                row_id=uid,
            )

    def _open_selected(self, row: int, _col: int) -> None:
        item = self.tv.item(row, 0)
        uid = item.data(Qt.UserRole) if item else None
        if uid and uid in self.employees:
            hist = self.history_provider(uid) if callable(self.history_provider) else ""
            dlg = EmployeeDetailDialog(
                uid, self.employees[uid], self.be, history_summary=hist,
                on_changed=self._refresh_after_change, parent=self,
            )
            dlg.exec()

    def _refresh_after_change(self) -> None:
        self.employees = self.be.employees()
        self._populate()
        if callable(self.on_changed):
            self.on_changed()


class SettingsDialog(QDialog):
    """Jendela terpisah untuk pengaturan kehadiran & retensi foto."""

    def __init__(self, parent_app: PortalHRApp) -> None:
        super().__init__(parent_app)
        self.main_app = parent_app
        self.be = parent_app.be
        self.office = dict(parent_app.office)

        self.setWindowTitle("Pengaturan — Portal HR")
        self.resize(720, 560)
        self.setMinimumSize(600, 440)
        self.setStyleSheet(STYLESHEET)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        body = QWidget(objectName="bg")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        eye = QLabel("KONFIGURASI", objectName="eyebrow")
        title = QLabel("Pengaturan kehadiran", objectName="pageTitle")
        desc = QLabel(
            "Disimpan di Appwrite dan langsung dipakai aplikasi karyawan pada absen berikutnya.",
            objectName="pageDesc",
        )
        desc.setWordWrap(True)
        layout.addWidget(eye)
        layout.addWidget(title)
        layout.addWidget(desc)

        loc_panel, l_layout = _make_panel("Lokasi kerja & ambang verifikasi")
        l_layout.setSpacing(10)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        self.set_entries: dict[str, QLineEdit] = {}
        fields = [
            ("lat", "Latitude kantor"),
            ("lng", "Longitude kantor"),
            ("radiusM", "Radius absen (meter)"),
            ("maxAccuracyM", "Akurasi GPS maksimal (meter)"),
            ("faceThreshold", "Ambang kecocokan wajah (0–1, naik = lebih ketat)"),
            ("spoofThreshold", "Ambang spoof (turun = lebih ketat)"),
            ("hrContact", "Kontak HR"),
        ]
        for i, (k, label) in enumerate(fields):
            cell = QVBoxLayout()
            cell.setContentsMargins(0, 2, 0, 2)
            cell.setSpacing(4)
            lbl = QLabel(label, objectName="fieldLabel")
            lbl.setWordWrap(True)
            entry = QLineEdit()
            entry.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            cell.addWidget(lbl)
            cell.addWidget(entry)
            self.set_entries[k] = entry

            if k == "hrContact":
                grid.addLayout(cell, i // 2, 0, 1, 2)
            else:
                grid.addLayout(cell, i // 2, i % 2)

        l_layout.addLayout(grid)

        btn_save = _make_btn("Simpan pengaturan", self.save_settings)
        btn_save.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        l_layout.addWidget(btn_save, alignment=Qt.AlignLeft)

        note = QLabel(
            "Terlambat setelah jam mulai = peringatan saja, tanpa denda otomatis. "
            "Pengingat 08:00/16:00 diatur karyawan di aplikasi Android.",
            objectName="muted",
        )
        note.setWordWrap(True)
        l_layout.addWidget(note)
        layout.addWidget(loc_panel)

        bucket_name = getattr(config, "APPWRITE_BUCKET", "berkas")
        endpoint = getattr(config, "APPWRITE_ENDPOINT", "https://sgp.cloud.appwrite.io/v1")
        purge_day = getattr(config, "PHOTO_PURGE_DAY", 10)

        ret_panel, ret_layout = _make_panel(
            "Foto & retensi",
            f"Bucket Appwrite '{bucket_name}' ({endpoint}). "
            "Foto master wajah permanen; riwayat kehadiran di Appwrite tetap selamanya.",
        )
        ret_layout.setSpacing(8)
        ret_info = QLabel(
            f"Foto absensi dari bulan SEBELUMNYA dihapus pada/setelah tanggal {purge_day} "
            "(otomatis saat aplikasi ini dibuka, sekali per bulan).",
        )
        ret_info.setWordWrap(True)
        ret_layout.addWidget(ret_info)

        self.lbl_purge = QLabel("", objectName="successLabel")
        ret_layout.addWidget(self.lbl_purge)

        btn_purge = _make_btn("Bersihkan foto bulan lalu sekarang", self._run_manual_purge, role="amber")
        btn_purge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        ret_layout.addWidget(btn_purge, alignment=Qt.AlignLeft)
        layout.addWidget(ret_panel)

        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(_make_btn("Tutup", self.accept, role="navy"))
        layout.addLayout(footer)

        scroll.setWidget(body)
        root.addWidget(scroll)
        self.fill_settings()

    def fill_settings(self) -> None:
        self.office = dict(self.main_app.office)
        for k, entry in self.set_entries.items():
            entry.setText(str(self.office.get(k, "")))
        try:
            last = self.be.last_purge()
        except Exception:
            last = None
        self.lbl_purge.setText(f"Pembersihan terakhir: {last or 'belum pernah'}")

    def save_settings(self) -> None:
        data: dict[str, object] = {}
        try:
            for k, entry in self.set_entries.items():
                val = entry.text().strip()
                data[k] = val if k == "hrContact" else float(val)
        except ValueError:
            QMessageBox.critical(self, "Pengaturan", "Nilai angka tidak valid.")
            return
        self.be.save_office(data)
        self.office.update(data)
        self.main_app.office.update(data)
        self.main_app.refresh_overview()
        self.main_app.say("Pengaturan tersimpan.")
        QMessageBox.information(self, "Pengaturan", "Pengaturan kehadiran berhasil disimpan.")

    def _run_manual_purge(self) -> None:
        self.main_app.purge(manual=True)
        self.fill_settings()


class PortalHRApp(QMainWindow):
    def __init__(self, backend: Backend) -> None:
        super().__init__()
        self.be = backend
        self.employees: dict = {}
        self.records: dict = {}
        self.absence_rows: dict = {}
        self.late_permission_rows: dict = {}
        self.pending_permission_rows: dict = {}
        self.overtime_rows: dict = {}
        self._overtime_seen: dict = {}
        self._overtime_poll_initialized = False
        self.office: dict = {}
        self.sel_uid: str | None = None
        self._child_windows: list[QDialog] = []
        self._today_rows_cache: list[tuple[str, str, str, str, int, str, str]] = []
        self._present_today_list: list[list[object]] = []
        self._absent_today_list: list[list[object]] = []
        self._late_today_list: list[list[object]] = []

        self.setWindowTitle("Portal HR")
        self.resize(BASE_W, BASE_H)
        self.setMinimumSize(920, 580)
        self._center_on_screen()

        central = QWidget(objectName="bg")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self._build_menu_bar()
        self._build_header(main_layout)
        self._build_tabs(main_layout)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)

        QTimer.singleShot(1500, lambda: self.purge(manual=False))
        self.overtime_timer = QTimer(self)
        self.overtime_timer.timeout.connect(self._poll_overtime_notifications)
        self.overtime_timer.start(12000)
        self.rejection_cleanup_timer = QTimer(self)
        self.rejection_cleanup_timer.timeout.connect(self._cleanup_rejections_periodic)
        self.rejection_cleanup_timer.start(60 * 60 * 1000)
        self.approval_timer = QTimer(self)
        self.approval_timer.timeout.connect(self.refresh_permission_badges)
        self.approval_timer.start(15000)

        self.say("Menghubungkan ke Appwrite dan memuat data...")
        QTimer.singleShot(100, self.reload_all)

    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()
        w = max(920, min(self.width(), avail.width()))
        h = max(580, min(self.height(), avail.height()))
        self.resize(w, h)
        x = avail.x() + (avail.width() - w) // 2
        y = avail.y() + (avail.height() - h) // 2
        self.move(x, y)

    def say(self, text: str) -> None:
        self.statusBar().showMessage(text)
        QApplication.processEvents()

    def _cleanup_rejections_periodic(self) -> None:
        try:
            removed = self.be.cleanup_rejections()
            if removed:
                self.say(f"{removed} tombstone penolakan kedaluwarsa dihapus.")
        except Exception as exc:
            self.say(f"Pembersihan tombstone gagal: {exc}")
            QMessageBox.warning(self, "Pembersihan penolakan gagal", str(exc))

    def _add_heading(self, layout: QVBoxLayout, eyebrow: str, title: str, description: str) -> None:
        lbl_eye = QLabel(eyebrow.upper(), objectName="eyebrow")
        lbl_title = QLabel(title, objectName="pageTitle")
        lbl_desc = QLabel(description, objectName="pageDesc")
        lbl_desc.setWordWrap(True)
        layout.addWidget(lbl_eye)
        layout.addWidget(lbl_title)
        layout.addWidget(lbl_desc)

    def _open_tab(self, tab_name: str) -> None:
        page = self.tabs.get(tab_name)
        if page is not None:
            self.nb.setCurrentWidget(page)

    def _build_menu_bar(self) -> None:
        menubar = self.menuBar()

        m_file = menubar.addMenu("&Berkas")
        act_reload = QAction("Muat Ulang Data", self)
        act_reload.setShortcut(QKeySequence("F5"))
        act_reload.triggered.connect(self.reload_all)
        m_file.addAction(act_reload)

        act_export = QAction("Ekspor Excel Absensi...", self)
        act_export.setShortcut(QKeySequence("Ctrl+E"))
        act_export.triggered.connect(self.export_excel)
        m_file.addAction(act_export)

        m_file.addSeparator()
        act_exit = QAction("Keluar", self)
        act_exit.setShortcut(QKeySequence("Ctrl+Q"))
        act_exit.triggered.connect(self.close)
        m_file.addAction(act_exit)

        m_att = menubar.addMenu("Ke&hadiran")
        for label, tab_key in (
            ("Ringkasan Hari Ini", "Ringkasan"),
            ("Riwayat Absensi", "Absensi"),
            ("Tidak Masuk && Cuti", "Tidak Masuk"),
            ("Izin Terlambat", "Izin Terlambat"),
            ("Lembur", "Lembur"),
        ):
            act = QAction(label, self)
            act.triggered.connect(lambda _checked=False, k=tab_key: self._open_tab(k))
            m_att.addAction(act)
        act_approval = QAction("Persetujuan Izin...", self)
        act_approval.triggered.connect(self.open_permission_approvals)
        m_att.addAction(act_approval)
        act_calendar = QAction("Kalender Hari Libur Indonesia...", self)
        act_calendar.triggered.connect(self.open_indonesia_calendar)
        m_att.addAction(act_calendar)

        m_emp = menubar.addMenu("&Karyawan")
        act_emp_tab = QAction("Kelola Karyawan", self)
        act_emp_tab.triggered.connect(lambda: self._open_tab("Karyawan"))
        m_emp.addAction(act_emp_tab)

        act_perm = QAction("Daftar Karyawan Tetap...", self)
        act_perm.triggered.connect(self.open_permanent_employees)
        m_emp.addAction(act_perm)

        act_pending = QAction("Daftar Tunggu / Persetujuan...", self)
        act_pending.triggered.connect(self.open_pending_applicants)
        m_emp.addAction(act_pending)

        m_cfg = menubar.addMenu("&Pengaturan")
        act_jadwal = QAction("Divisi && Jadwal Kerja...", self)
        act_jadwal.triggered.connect(self.open_schedule_window)
        m_cfg.addAction(act_jadwal)
        act_settings = QAction("Pengaturan Kehadiran && Retensi...", self)
        act_settings.setShortcut(QKeySequence("Ctrl+,"))
        act_settings.triggered.connect(self.open_settings_window)
        m_cfg.addAction(act_settings)

        act_purge = QAction("Bersihkan Foto Bulan Lalu Sekarang", self)
        act_purge.triggered.connect(lambda: self.purge(manual=True))
        m_cfg.addAction(act_purge)

        m_help = menubar.addMenu("&Bantuan")
        act_about = QAction("Tentang Portal HR", self)
        act_about.triggered.connect(self._show_about)
        m_help.addAction(act_about)

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "Tentang Portal HR",
            "Portal HR",
        )

    def _build_header(self, parent_layout: QVBoxLayout) -> None:
        header = QWidget(objectName="header")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 12, 20, 12)
        h_layout.setSpacing(10)

        badge = QLabel("H", objectName="headerBadge")
        badge.setFixedSize(38, 38)
        badge.setAlignment(Qt.AlignCenter)
        h_layout.addWidget(badge)

        h_layout.addWidget(QLabel("Portal HR", objectName="headerTitle"))
        h_layout.addStretch()

        h_layout.addWidget(_make_btn("Daftar Karyawan Tetap", self.open_permanent_employees))
        h_layout.addWidget(_make_btn("Muat ulang", self.reload_all))

        parent_layout.addWidget(header)

    def _build_tabs(self, parent_layout: QVBoxLayout) -> None:
        container = QWidget()
        c_layout = QVBoxLayout(container)
        c_layout.setContentsMargins(18, 12, 18, 4)

        self.nb = QTabWidget()
        self.tabs: dict[str, QWidget] = {}
        for name in ("Ringkasan", "Absensi", "Tidak Masuk", "Izin Terlambat", "Lembur", "Karyawan", "Pengawasan Tim", "Pendaftar"):
            page = QWidget()
            p_layout = QVBoxLayout(page)
            p_layout.setContentsMargins(14, 12, 14, 12)
            p_layout.setSpacing(8)
            self.nb.addTab(page, name)
            self.tabs[name] = page

        c_layout.addWidget(self.nb)
        parent_layout.addWidget(container, stretch=1)

        self._build_overview()
        self._build_attendance()
        self._build_absences()
        self._build_late_permissions()
        self._build_overtimes()
        self._build_employees()
        self._build_team_monitoring()
        self._build_applicants_tab()
        self.nb.currentChanged.connect(self._on_main_tab_changed)

    def _on_main_tab_changed(self, index: int) -> None:
        page = self.nb.widget(index)
        if page is self.tabs.get("Pendaftar"):
            self.refresh_applicants_tab()
        elif page is self.tabs.get("Pengawasan Tim"):
            self.refresh_team_monitoring()

    def _employee_history_summary(self, uid: str) -> str:
        year_str = str(dt.datetime.now(WIB).year)

        def _in_current_year(val: object) -> bool:
            parsed = _parse_any_date(val)
            if parsed:
                return str(parsed.year) == year_str
            return year_str in str(val or "")

        late_perm_count = sum(
            1
            for r in self.late_permission_rows.values()
            if r.get("uid") == uid
            and str(r.get("status") or "").lower() == "approved"
            and _in_current_year(r.get("date"))
        )

        leave_count = 0
        unapproved_absent_count = 0
        for r in self.absence_rows.values():
            if r.get("uid") != uid:
                continue
            status = str(r.get("status") or "").lower()
            d_val = r.get("startDate") or r.get("date")
            if d_val and not _in_current_year(d_val):
                continue
            category = str(r.get("category") or "").strip().lower()
            if status == "approved":
                if "cuti" in category:
                    leave_count += 1
                else:
                    unapproved_absent_count += 1

        return (
            f"Riwayat tahun {year_str}:  "
            f"Izin terlambat: {late_perm_count}x  ·  "
            f"Ambil cuti: {leave_count}x  ·  "
            f"Tidak masuk (tanpa izin): {unapproved_absent_count}x"
        )

    def _employee_lifecycle_history_summary(self, uid: str, employee: dict | None = None) -> str:
        employee = employee or self.employees.get(uid, {})
        current = str(employee.get("status") or "active")
        labels = {"active": "Aktif", "leave": "Cuti", "inactive": "Nonaktif", "terminated": "Keluar",
                  "pending": "Menunggu", "invited": "Diundang", "face_ready": "Siap aktivasi"}
        lines = [f"Status saat ini: {labels.get(current, current)}"]
        try:
            history = self.be.employee_lifecycle_history(uid, 50)
        except Exception as exc:
            return "Riwayat siklus karyawan\n" + "\n".join(lines) + f"\nRiwayat audit tidak dapat dimuat: {exc}"
        if not history:
            lines.append("Belum ada perubahan status tercatat.")
        for item in history:
            at = str(item.get("at") or "")
            try:
                parsed = dt.datetime.fromisoformat(at.replace("Z", "+00:00"))
                at = parsed.astimezone(WIB).strftime("%d-%m-%Y %H:%M WIB")
            except Exception:
                pass
            from_label = labels.get(item.get("from"), item.get("from"))
            to_label = labels.get(item.get("to"), item.get("to"))
            effective = _fmt_date_id(item.get("effectiveDate")) if item.get("effectiveDate") else "—"
            lines.append(f"• {from_label} → {to_label} | Berlaku: {effective} | Dicatat: {at or '—'}\n  Alasan: {item.get('reason') or '—'}\n  Dicatat oleh: {item.get('actor') or '—'}")
            if item.get("employeeConsent"):
                lines.append(f"  Persetujuan karyawan: {item['employeeConsent']}")
        return "Riwayat siklus karyawan\n" + "\n".join(lines)

    def open_permanent_employees(self) -> None:
        dlg = PermanentEmployeesDialog(
            self.employees,
            self.be,
            history_provider=self._employee_history_summary,
            parent=self,
        )
        self._child_windows.append(dlg)
        dlg.exec()

    def open_pending_applicants(self) -> None:
        dlg = PendingApplicantsDialog(
            self.employees,
            self.be,
            on_changed=self.reload_all,
            history_provider=self._employee_history_summary,
            parent=self,
        )
        self._child_windows.append(dlg)
        dlg.exec()

    def open_schedule_window(self) -> None:
        from jadwal_hr import JadwalDialog
        JadwalDialog(self.employees, self.be, self).exec()
        self.reload_all()

    def open_settings_window(self) -> None:
        dlg = SettingsDialog(self)
        self._child_windows.append(dlg)
        dlg.exec()

    def open_card_detail(self, card_key: str) -> None:
        if card_key == "Persetujuan izin":
            self.open_permission_approvals()
            return
        if card_key == "Menunggu persetujuan":
            rows = [
                [
                    e.get("name", ""),
                    e.get("status", ""),
                    e.get("position") or "(belum diisi)",
                    _get_job_section(e) or "—",
                    e.get("phone", ""),
                ]
                for uid, e in sorted(self.employees.items(), key=lambda x: str(x[1].get("name", "")).casefold())
                if e.get("status") in ("pending", "invited", "face_ready")
            ]
            cols = [
                ("nama", "Nama", 180),
                ("status", "Tahap", 100),
                ("jabatan", "Jabatan", 130),
                ("posisi", "Posisi Pekerjaan", 145),
                ("telepon", "Telepon", 125),
            ]
            dlg = DashboardDetailDialog(
                "Menunggu Persetujuan",
                "Pendaftar yang masih menjalani proses rekrutmen. Gunakan menu Pendaftaran Karyawan untuk tindakan.",
                cols,
                rows,
                parent=self,
            )
        elif card_key == "Hadir hari ini":
            cols = [
                ("nama", "Nama", 180),
                ("jabatan", "Jabatan", 130),
                ("posisi", "Posisi Pekerjaan", 140),
                ("masuk", "Masuk", 75),
                ("pulang", "Pulang", 75),
            ]
            dlg = DashboardDetailDialog(
                "Hadir Hari Ini",
                "Daftar karyawan yang sudah melakukan absen masuk hari ini.",
                cols,
                self._present_today_list,
                parent=self,
            )
        elif card_key == "Tidak masuk hari ini":
            cols = [
                ("nama", "Nama", 180),
                ("jabatan", "Jabatan", 130),
                ("posisi", "Posisi Pekerjaan", 140),
                ("keterangan", "Keterangan", 240),
            ]
            dlg = DashboardDetailDialog(
                "Tidak Masuk Hari Ini",
                "Daftar karyawan aktif yang belum absen masuk atau tercatat tidak masuk/cuti hari ini.",
                cols,
                self._absent_today_list,
                parent=self,
            )
        else:
            cols = [
                ("nama", "Nama", 180),
                ("jabatan", "Jabatan", 130),
                ("masuk", "Masuk", 75),
                ("telat", "Telat (mnt)", 95),
                ("catatan", "Catatan", 220),
            ]
            dlg = DashboardDetailDialog(
                "Terlambat Hari Ini",
                "Daftar karyawan yang terlambat masuk hari ini.",
                cols,
                self._late_today_list,
                parent=self,
            )

        self._child_windows.append(dlg)
        dlg.exec()

    def _build_overview(self) -> None:
        layout = self.tabs["Ringkasan"].layout()
        self._add_heading(
            layout,
            "Dashboard HR",
            "Ringkasan kehadiran hari ini",
            "Angka dihitung dari data Appwrite secara langsung. Klik kartu indikator untuk melihat siapa saja.",
        )
        # Judul dan tombol dashboard dalam satu baris, tombol rata kanan.
        judul = layout.itemAt(layout.count() - 2).widget()
        posisi = layout.indexOf(judul)
        layout.removeWidget(judul)
        baris = QHBoxLayout()
        baris.addWidget(judul)
        baris.addStretch()
        baris.addWidget(_make_btn("Pemberitahuan", self.open_notifications))
        baris.addWidget(_make_btn("Surat Peringatan", self.open_warning_letters))
        baris.addWidget(_make_btn("Status Sistem", self.open_system_status, role="navy"))
        baris.addWidget(_make_btn("Kalender Nasional", self.open_indonesia_calendar, role="navy"))
        layout.insertLayout(posisi, baris)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(8)
        self.card_vals: dict[str, QLabel] = {}
        card_order = ("Persetujuan izin", "Hadir hari ini", "Tidak masuk hari ini", "Terlambat hari ini")

        for label in card_order:
            card = ClickableCard(lambda _checked=False, k=label: self.open_card_detail(k))
            c_layout = QVBoxLayout(card)
            c_layout.setContentsMargins(12, 10, 12, 10)
            c_layout.setSpacing(2)

            title_lbl = QLabel(label, objectName="cardTitleLink")
            c_layout.addWidget(title_lbl)

            val_lbl = QLabel("0", objectName="cardValue")
            if label == "Persetujuan izin":
                val_lbl.setStyleSheet("color: #0f766e;")
            c_layout.addWidget(val_lbl)
            self.card_vals[label] = val_lbl

            hint_lbl = QLabel("Lihat daftar →", objectName="cardHintLink")
            c_layout.addWidget(hint_lbl)

            cards_row.addWidget(card)
        layout.addLayout(cards_row)

        panel, p_layout = _make_panel("Absensi hari ini", "Karyawan aktif yang belum absen ditampilkan di bawah tabel.")

        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(8)
        self.ov_search = QLineEdit()
        self.ov_search.setPlaceholderText("Filter nama / jabatan / catatan...")
        self.ov_search.textChanged.connect(self._render_overview_table)
        filter_bar.addWidget(self.ov_search, stretch=1)

        self.ov_filter_status = QComboBox()
        self.ov_filter_status.addItems(["Semua status", "Terlambat saja", "Ada catatan", "Tepat waktu"])
        self.ov_filter_status.currentIndexChanged.connect(self._render_overview_table)
        filter_bar.addWidget(self.ov_filter_status)

        self.ov_sort_combo = QComboBox()
        self.ov_sort_combo.addItems(["Urut: Nama (A-Z)", "Urut: Masuk", "Urut: Telat terbanyak"])
        self.ov_sort_combo.currentIndexChanged.connect(self._apply_overview_sort_preset)
        filter_bar.addWidget(self.ov_sort_combo)

        p_layout.addLayout(filter_bar)

        cols = [
            ("nama", "Nama", 190),
            ("jabatan", "Jabatan", 130),
            ("masuk", "Masuk", 75),
            ("pulang", "Pulang", 75),
            ("telat", "Telat (mnt)", 90),
            ("catatan", "Catatan", 280),
        ]
        self.tv_today = _make_table(cols, sortable=True)
        p_layout.addWidget(self.tv_today)

        self.lbl_missing = QLabel("", objectName="warningLabel")
        self.lbl_missing.setWordWrap(True)
        p_layout.addWidget(self.lbl_missing)

        layout.addWidget(panel, stretch=1)

    def _apply_overview_sort_preset(self, idx: int) -> None:
        if idx == 0:
            self.tv_today.sortItems(0, Qt.AscendingOrder)
        elif idx == 1:
            self.tv_today.sortItems(2, Qt.AscendingOrder)
        elif idx == 2:
            self.tv_today.sortItems(4, Qt.DescendingOrder)

    def _render_overview_table(self) -> None:
        query = self.ov_search.text().strip().casefold()
        mode = self.ov_filter_status.currentText()
        self.tv_today.setRowCount(0)

        for name, pos, masuk, pulang, late_val, flags_str, status_tag in self._today_rows_cache:
            if mode == "Terlambat saja" and status_tag != "late":
                continue
            if mode == "Ada catatan" and status_tag != "flagged":
                continue
            if mode == "Tepat waktu" and status_tag != "ontime":
                continue
            haystack = f"{name} {pos} {masuk} {pulang} {late_val} {flags_str}".casefold()
            if query and query not in haystack:
                continue
            _set_row(
                self.tv_today,
                self.tv_today.rowCount(),
                [name, pos, masuk, pulang, late_val if late_val else 0, flags_str],
            )

    def _approved_absence_map_today(self, today_date: dt.date) -> dict[str, str]:
        result: dict[str, str] = {}
        for row in self.absence_rows.values():
            if str(row.get("status") or "").lower() != "approved":
                continue
            start = _parse_any_date(row.get("startDate") or row.get("date"))
            end = _parse_any_date(row.get("endDate") or row.get("date") or start)
            uid = str(row.get("uid") or "")
            if uid and start and end and start <= today_date <= end:
                cat = str(row.get("category") or "Tidak Masuk").strip()
                reason = str(row.get("reason") or "").strip()
                result[uid] = f"{cat}: {reason}" if reason else cat
        return result

    def refresh_overview(self) -> None:
        today_dt = dt.datetime.now(WIB).date()
        today_iso = today_dt.isoformat()
        recs = {r.get("uid"): r for _, r in self.be.attendance(today_iso, today_iso)}
        active = [(u, e) for u, e in self.employees.items() if e.get("status") == "active"]
        approved_abs_map = self._approved_absence_map_today(today_dt)

        hadir = 0
        telat = 0
        missing_names: list[str] = []
        rows_cache = []
        present_list: list[list[object]] = []
        absent_list: list[list[object]] = []
        late_list: list[list[object]] = []

        for uid, e in sorted(active, key=lambda x: str(x[1].get("name", "")).casefold()):
            emp_name = str(e.get("name") or uid)
            pos_str = str(e.get("position") or "")
            sec_str = _get_job_section(e) or "—"
            r = recs.get(uid)
            if not r or not r.get("checkIn"):
                missing_names.append(emp_name)
                ket = approved_abs_map.get(uid) or "Belum absen masuk"
                absent_list.append([emp_name, pos_str, sec_str, ket])
                continue

            hadir += 1
            masuk_str = hhmm(r["checkIn"]["ts"])
            pulang_str = hhmm((r.get("checkOut") or {}).get("ts"))
            present_list.append([emp_name, pos_str, sec_str, masuk_str, pulang_str])

            late = late_minutes(r["checkIn"]["ts"], r["checkIn"].get("scheduleStart") or "08:00")
            fl = entry_flags(r["checkIn"], self.office) + entry_flags(r.get("checkOut"), self.office)
            flags_str = ", ".join(fl)
            if late:
                telat += 1
                late_list.append([emp_name, pos_str, masuk_str, int(late), flags_str or "Terlambat"])
                tag = "late"
            elif flags_str:
                tag = "flagged"
            else:
                tag = "ontime"
            rows_cache.append((
                emp_name,
                pos_str,
                masuk_str,
                pulang_str,
                int(late or 0),
                flags_str,
                tag,
            ))

        self._today_rows_cache = rows_cache
        self._present_today_list = present_list
        self._absent_today_list = absent_list
        self._late_today_list = late_list
        self._render_overview_table()

        pending_permissions = sum(1 for r in self.pending_permission_rows.values() if r.get("status") == "pending")
        for k, v in (
            ("Persetujuan izin", pending_permissions),
            ("Hadir hari ini", hadir),
            ("Tidak masuk hari ini", len(absent_list)),
            ("Terlambat hari ini", telat),
        ):
            self.card_vals[k].setText(str(v))
        if "Persetujuan izin" in self.card_vals:
            self.card_vals["Persetujuan izin"].setStyleSheet(
                "color: #b42318; font-weight: 800;" if pending_permissions else "color: #0f766e; font-weight: 800;"
            )

        self.lbl_missing.setText(("Belum absen: " + ", ".join(missing_names)) if missing_names else "")

    def _build_applicants_tab(self) -> None:
        layout = self.tabs["Pendaftar"].layout()
        self._add_heading(layout, "Rekrutmen", "Pendaftar", "Daftar calon karyawan yang masih menjalani proses rekrutmen.")
        panel, p_layout = _make_panel("Pendaftar dalam proses")
        bar = QHBoxLayout()
        bar.addWidget(_make_btn("Muat pendaftar", self.refresh_applicants_tab))
        bar.addStretch()
        bar.addWidget(_make_btn("Kelola / proses pendaftar", self.open_pending_applicants))
        p_layout.addLayout(bar)
        self.tv_applicants = _make_table([
            ("nama", "Nama", 190), ("status", "Tahap", 110),
            ("jabatan", "Jabatan", 150), ("telepon", "Telepon", 140)
        ], sortable=True)
        self.tv_applicants.cellDoubleClicked.connect(lambda *_: self.open_pending_applicants())
        p_layout.addWidget(self.tv_applicants)
        layout.addWidget(panel, stretch=1)

    def refresh_applicants_tab(self) -> None:
        if not hasattr(self, "tv_applicants"):
            return
        self.tv_applicants.setRowCount(0)
        rows = [(uid, e) for uid, e in self.employees.items()
                if e.get("status") in ("pending", "invited", "face_ready")]
        rows.sort(key=lambda x: str(x[1].get("name", "")).casefold())
        for uid, e in rows:
            _set_row(self.tv_applicants, self.tv_applicants.rowCount(), [
                e.get("name", ""), e.get("status", "pending"),
                e.get("position") or "—", e.get("phone", "")
            ], row_id=uid)
        idx = self.nb.indexOf(self.tabs["Pendaftar"])
        if idx >= 0:
            self.nb.setTabText(idx, f"Pendaftar ({len(rows)})")

    def _fetch_pending_permission_rows(self) -> dict:
        pending = {}
        for rid, row in self.be.late_permission_requests(500):
            if str(row.get("status") or "pending").lower() == "pending":
                pending[f"late|{rid}"] = {**row, "_kind": "late", "_rid": rid}
        for rid, row in self.be.absence_requests(500):
            if str(row.get("status") or "pending").lower() == "pending":
                pending[f"absence|{rid}"] = {**row, "_kind": "absence", "_rid": rid}
        return pending

    def _permission_dialog_rows(self, pending: dict) -> list[tuple[str, list[object]]]:
        ordered = sorted(pending.items(), key=lambda x: str(x[1].get("date") or x[1].get("startDate") or ""), reverse=True)
        result = []
        for key, row in ordered:
            kind = row.get("_kind")
            date_value = row.get("date") or row.get("startDate") or ""
            date_end = row.get("endDate") or date_value
            date_label = _fmt_date_id(date_value)
            if date_end != date_value:
                date_label += " – " + _fmt_date_id(date_end)
            if kind == "late":
                kind_label = "Datang Terlambat"
                reason = f"{row.get('reason', '')} · diminta {row.get('requestedTime', '—')}"
            else:
                kind_label = row.get("category") or "Tidak Masuk"
                reason = row.get("reason", "")
            name = row.get("name") or self.employees.get(row.get("uid"), {}).get("name", row.get("uid", ""))
            result.append((key, [date_label, name, kind_label, reason, "Menunggu"]))
        return result

    def open_notifications(self) -> None:
        from pemberitahuan_hr import PemberitahuanDialog
        PemberitahuanDialog(self.be, self).exec()

    def open_system_status(self) -> None:
        from status_sistem import StatusSistemDialog
        StatusSistemDialog(self.be, self).exec()

    def open_warning_letters(self) -> None:
        from surat_peringatan_hr import SuratPeringatanDialog
        SuratPeringatanDialog(self.be, self).exec()

    def open_indonesia_calendar(self) -> None:
        dlg = IndonesiaCalendarDialog(self.be, self)
        dlg.exec()

    def open_permission_approvals(self) -> None:
        try:
            self.pending_permission_rows = self._fetch_pending_permission_rows()
            count = len(self.pending_permission_rows)
            if "Persetujuan izin" in self.card_vals:
                self.card_vals["Persetujuan izin"].setText(str(count))
                self.card_vals["Persetujuan izin"].setStyleSheet(
                    "color: #b42318; font-weight: 800;" if count else "color: #0f766e; font-weight: 800;"
                )
            dlg = PermissionApprovalsDialog(
                self._permission_dialog_rows(self.pending_permission_rows),
                self._review_permission_from_dialog,
                parent=self,
            )
            self._child_windows.append(dlg)
            dlg.exec()
        except Exception as exc:
            QMessageBox.critical(self, "Persetujuan izin", str(exc))

    def _review_permission_from_dialog(self, key: str, status: str) -> None:
        row = self.pending_permission_rows.get(key)
        if not row:
            QMessageBox.information(self, "Persetujuan izin", "Pengajuan tidak ditemukan atau sudah diproses. Muat ulang daftar.")
            return
        label = "menyetujui" if status == "approved" else "menolak"
        if QMessageBox.question(self, "Konfirmasi", f"Anda yakin {label} pengajuan {row.get('_kind')} ini?") != QMessageBox.Yes:
            return
        try:
            if row.get("_kind") == "late":
                self.be.update_late_permission_status(row["_rid"], status)
            else:
                self.be.update_absence_status(row["_rid"], status)
            self.pending_permission_rows = self._fetch_pending_permission_rows()
            self.say("Status persetujuan izin berhasil diperbarui.")
            self.load_absences()
            self.load_late_permissions()
            for dlg in reversed(self._child_windows):
                if isinstance(dlg, PermissionApprovalsDialog) and dlg.isVisible():
                    dlg.accept()
                    break
            self.open_permission_approvals()
        except Exception as exc:
            QMessageBox.critical(self, "Persetujuan izin", str(exc))

    def refresh_permission_badges(self) -> None:
        try:
            self.employees = self.be.employees()
            applicant_count = sum(1 for e in self.employees.values()
                                 if e.get("status") in ("pending", "invited", "face_ready"))
            applicant_idx = self.nb.indexOf(self.tabs["Pendaftar"])
            if applicant_idx >= 0:
                self.nb.setTabText(applicant_idx, f"Pendaftar ({applicant_count})")
            if self.nb.currentWidget() is not self.tabs["Pendaftar"]:
                self.refresh_applicants_tab()

            self.pending_permission_rows = self._fetch_pending_permission_rows()
            pending_count = len(self.pending_permission_rows)
            if "Persetujuan izin" in self.card_vals:
                self.card_vals["Persetujuan izin"].setText(str(pending_count))
                self.card_vals["Persetujuan izin"].setStyleSheet(
                    "color: #b42318; font-weight: 800;" if pending_count else "color: #0f766e; font-weight: 800;"
                )
        except Exception as exc:
            self.say(f"Indikator persetujuan belum dapat diperbarui: {exc}")

    def _build_employees(self) -> None:
        layout = self.tabs["Karyawan"].layout()
        self._add_heading(
            layout,
            "Data karyawan",
            "Karyawan",
            "Pilih karyawan, atur jabatan & posisi pekerjaan, lalu simpan. Klik judul kolom untuk menyortir.",
        )

        row_layout = QHBoxLayout()
        row_layout.setSpacing(10)

        left_panel, l_layout = _make_panel()

        f_bar1 = QHBoxLayout()
        f_bar1.setSpacing(6)
        self.emp_search = QLineEdit()
        self.emp_search.setPlaceholderText("Cari nama / email / posisi...")
        self.emp_search.textChanged.connect(self.refresh_employees)
        f_bar1.addWidget(self.emp_search, stretch=1)

        self.emp_job_filter = QComboBox()
        self.emp_job_filter.addItem("Semua jabatan")
        self.emp_job_filter.currentIndexChanged.connect(self.refresh_employees)
        f_bar1.addWidget(self.emp_job_filter)

        self.emp_dev_filter = QComboBox()
        self.emp_dev_filter.addItems(["Semua perangkat", "Terikat", "Bebas"])
        self.emp_dev_filter.currentIndexChanged.connect(self.refresh_employees)
        f_bar1.addWidget(self.emp_dev_filter)

        self.emp_sort_combo = QComboBox()
        self.emp_sort_combo.addItems(["Urut: Nama (A-Z)", "Urut: Jabatan", "Urut: Posisi Pekerjaan"])
        self.emp_sort_combo.currentIndexChanged.connect(self._apply_emp_sort_preset)
        f_bar1.addWidget(self.emp_sort_combo)
        l_layout.addLayout(f_bar1)

        cols = [
            ("nama", "Nama", 150),
            ("email", "Email", 180),
            ("umur", "Umur", 65),
            ("status", "Status", 75),
            ("role", "Jabatan HR", 125),
            ("jabatan", "Posisi", 115),
            ("posisi", "Bagian", 130),
            ("divisi", "Divisi", 110),
            ("jam", "Jam kerja", 90),
            ("hp", "Perangkat", 75),
            ("manager", "Koordinator", 120),
        ]
        self.tv_emp = _make_table(cols, sortable=True)
        self.tv_emp.itemSelectionChanged.connect(lambda: self._on_emp_table_select(self.tv_emp))
        l_layout.addWidget(self.tv_emp)
        row_layout.addWidget(left_panel, stretch=1)

        right_panel, _ = _make_panel()
        right_panel.setFixedWidth(320)
        r_outer_layout = right_panel.layout()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        right_body = QWidget()
        right_body.setStyleSheet(f"background-color: {WHITE};")
        r_layout = QVBoxLayout(right_body)
        r_layout.setContentsMargins(0, 0, 4, 0)
        r_layout.setSpacing(6)

        r_layout.addWidget(QLabel("Detail & tindakan", objectName="panelTitle"))

        self.lbl_photo = QLabel("(foto master)")
        self.lbl_photo.setFixedSize(150, 150)
        self.lbl_photo.setAlignment(Qt.AlignCenter)
        self.lbl_photo.setStyleSheet(f"background-color: #F0F4F7; color: {MUTED}; border-radius: 6px;")
        r_layout.addWidget(self.lbl_photo, alignment=Qt.AlignHCenter)

        self.lbl_emp = QLabel("Pilih karyawan")
        self.lbl_emp.setWordWrap(True)
        r_layout.addWidget(self.lbl_emp)

        self.lbl_emp_history = QLabel("Riwayat: —", objectName="historyBox")
        self.lbl_emp_history.setWordWrap(True)
        r_layout.addWidget(self.lbl_emp_history)
        self.lbl_emp_lifecycle = QLabel("Riwayat siklus karyawan: —", objectName="historyBox")
        self.lbl_emp_lifecycle.setWordWrap(True)
        self.lbl_emp_lifecycle.setTextInteractionFlags(Qt.TextSelectableByMouse)
        r_layout.addWidget(self.lbl_emp_lifecycle)

        r_layout.addWidget(QLabel("Jabatan", objectName="fieldLabel"))
        self.e_pos = QLineEdit()
        self.e_pos.setPlaceholderText("Mis. Operator, Admin, Staff")
        r_layout.addWidget(self.e_pos)

        r_layout.addWidget(QLabel("Posisi Pekerjaan (Bagian / Unit)", objectName="fieldLabel"))
        self.e_job_section = QLineEdit()
        self.e_job_section.setPlaceholderText("Mis. Operator CNC / Wirecut / Packing")
        r_layout.addWidget(self.e_job_section)

        r_layout.addWidget(QLabel("Divisi", objectName="fieldLabel"))
        self.e_division = QLineEdit()
        self.e_division.setPlaceholderText("Mis. Produksi / Gudang / Administrasi")
        r_layout.addWidget(self.e_division)

        jam_row = QHBoxLayout()
        jam_row.addWidget(QLabel("Masuk", objectName="fieldLabel"))
        self.e_start = QLineEdit()
        self.e_start.setMaximumWidth(72)
        jam_row.addWidget(self.e_start)
        jam_row.addWidget(QLabel("Pulang", objectName="fieldLabel"))
        self.e_end = QLineEdit()
        self.e_end.setMaximumWidth(72)
        jam_row.addWidget(self.e_end)
        jam_row.addStretch()
        r_layout.addLayout(jam_row)

        r_layout.addWidget(QLabel("Status", objectName="fieldLabel"))
        self.cb_status = QComboBox()
        self.cb_status.addItems(["active", "leave", "inactive", "terminated"])
        r_layout.addWidget(self.cb_status)

        r_layout.addWidget(QLabel("Pengawasan Tim", objectName="fieldLabel"))
        self.cb_coordinator = QCheckBox("Akun ini adalah Mandor / Koordinator")
        r_layout.addWidget(self.cb_coordinator)
        r_layout.addWidget(QLabel("Satu Mandor/Koordinator untuk setiap kombinasi posisi dan bagian. Anak buah akan ditentukan otomatis dari kombinasi yang sama.", objectName="muted"))

        r_layout.addSpacing(4)
        r_layout.addWidget(_make_btn("Tetapkan jabatan & posisi / simpan", self.save_employee))
        r_layout.addWidget(_make_btn("Reset perangkat (ganti HP)", self.reset_device, role="amber"))
        r_layout.addWidget(_make_btn("Hapus data & daftar ulang wajah", self.reset_face, role="red"))
        r_layout.addStretch()

        scroll.setWidget(right_body)
        r_outer_layout.addWidget(scroll)
        row_layout.addWidget(right_panel)

        layout.addLayout(row_layout, stretch=1)

    def _sync_job_filter_options(self) -> None:
        current = self.emp_job_filter.currentText()
        positions = sorted({
            str(e.get("position") or "").strip()
            for e in self.employees.values()
            if str(e.get("position") or "").strip()
        }, key=str.casefold)
        self.emp_job_filter.blockSignals(True)
        self.emp_job_filter.clear()
        self.emp_job_filter.addItem("Semua jabatan")
        self.emp_job_filter.addItem("(Belum ada jabatan)")
        for p in positions:
            self.emp_job_filter.addItem(p)
        idx = self.emp_job_filter.findText(current)
        self.emp_job_filter.setCurrentIndex(idx if idx >= 0 else 0)
        self.emp_job_filter.blockSignals(False)

    def _apply_emp_sort_preset(self, idx: int) -> None:
        col_map = {0: (0, Qt.AscendingOrder), 1: (4, Qt.AscendingOrder), 2: (5, Qt.AscendingOrder)}
        col, order = col_map.get(idx, (0, Qt.AscendingOrder))
        self.tv_emp.sortItems(col, order)

    def refresh_employees(self) -> None:
        self._sync_job_filter_options()
        self.tv_emp.setRowCount(0)

        q = self.emp_search.text().strip().casefold() if hasattr(self, "emp_search") else ""
        job_f = self.emp_job_filter.currentText() if hasattr(self, "emp_job_filter") else "Semua jabatan"
        dev_f = self.emp_dev_filter.currentText() if hasattr(self, "emp_dev_filter") else "Semua perangkat"

        for uid, e in sorted(self.employees.items(), key=lambda x: str(x[1].get("name", "")).casefold()):
            if e.get("status") in ("pending", "invited", "face_ready"):
                continue
            pos_val = str(e.get("position") or "").strip()
            sec_val = _get_job_section(e)
            dev_state = "terikat" if e.get("deviceId") else "bebas"

            if job_f == "(Belum ada jabatan)" and pos_val:
                continue
            if job_f not in ("Semua jabatan", "(Belum ada jabatan)") and pos_val != job_f:
                continue
            if dev_f == "Terikat" and dev_state != "terikat":
                continue
            if dev_f == "Bebas" and dev_state != "bebas":
                continue

            hay = f"{e.get('name', '')} {e.get('email', '')} {pos_val} {sec_val}".casefold()
            if q and q not in hay:
                continue

            _set_row(
                self.tv_emp,
                self.tv_emp.rowCount(),
                [
                    e.get("name", ""),
                    e.get("email", ""),
                    (f"{_age_years(e.get('birthDate'))} th" if _age_years(e.get("birthDate")) != "—" else "—"),
                    e.get("status", ""),
                    ("Mandor/Koordinator" if e.get("isCoordinator") is True else "Karyawan"),
                    pos_val or "(kosong)",
                    sec_val or "—",
                    e.get("division") or e.get("divisionName") or "—",
                    f"{e.get('workStart', '')}-{e.get('workEnd', '')}",
                    dev_state,
                    self._team_lead_name(e),
                ],
                row_id=uid,
            )

    @staticmethod
    def _team_group_key(emp: dict) -> tuple[str, str, str]:
        return (" ".join(str(emp.get("position") or "").strip().casefold().split()),
                " ".join(_get_job_section(emp).strip().casefold().split()),
                " ".join(str(emp.get("division") or emp.get("divisionName") or "").strip().casefold().split()))

    def _team_lead_name(self, emp: dict) -> str:
        key = self._team_group_key(emp)
        for uid, candidate in self.employees.items():
            if uid != str(emp.get("uid") or "") and candidate.get("status") == "active" and candidate.get("isCoordinator") is True and self._team_group_key(candidate) == key:
                return str(candidate.get("name") or uid)
        if emp.get("isCoordinator") is True and emp.get("status") == "active":
            return str(emp.get("name") or "Mandor")
        return "—"

    def _on_emp_table_select(self, tv: QTableWidget) -> None:
        uid = _selected_id(tv)
        if not uid or uid not in self.employees:
            return
        self.sel_uid = uid
        e = self.employees[uid]
        sec_val = _get_job_section(e)
        birth_id = _fmt_date_id(e.get("birthDate"))
        age_id = _age_years(e.get("birthDate"))
        self.lbl_emp.setText(
            f"{e.get('name', '')}\n{e.get('email', '')}\nHP: {e.get('phone', '')}\n"
            f"Posisi: {sec_val or '—'}\nAlamat: {e.get('address', '')}\nLahir: {birth_id} · Umur: {age_id + ' tahun' if age_id != '—' else '—'}"
        )
        self.lbl_emp_history.setText(self._employee_history_summary(uid))
        self.lbl_emp_lifecycle.setText(self._employee_lifecycle_history_summary(uid, e))
        self.e_pos.setText(str(e.get("position") or ""))
        self.e_job_section.setText(sec_val)
        self.e_division.setText(str(e.get("division") or e.get("divisionName") or ""))
        self.e_start.setText(str(e.get("workStart") or config.WORK_START))
        self.e_end.setText(str(e.get("workEnd") or config.WORK_END))
        status_val = str(e.get("status") or "active")
        idx = self.cb_status.findText(status_val)
        if idx >= 0:
            self.cb_status.setCurrentIndex(idx)
        self.cb_coordinator.setChecked(bool(e.get("isCoordinator", False)))

        photo_path = e.get("masterPhoto") or f"master/{uid}.jpg"
        try:
            raw = self.be.photo(photo_path)
            pix = QPixmap()
            pix.loadFromData(raw)
            if not pix.isNull():
                self.lbl_photo.setPixmap(pix.scaled(150, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                return
        except Exception:
            pass
        self.lbl_photo.setPixmap(QPixmap())
        self.lbl_photo.setText("(foto master tidak tersedia)")

    def save_employee(self) -> None:
        if not self.sel_uid:
            return
        current = self.employees.get(self.sel_uid, {})
        if current.get("status") in ("pending", "invited", "face_ready"):
            QMessageBox.warning(
                self, "Alur pendaftaran",
                "Pendaftar baru hanya dapat diproses melalui menu Pendaftaran Karyawan. "
                "Aktivasi mensyaratkan status face_ready.",
            )
            return
        pos = self.e_pos.text().strip()
        job_sec = self.e_job_section.text().strip()
        division = self.e_division.text().strip()
        st = self.cb_status.currentText()
        ws = self.e_start.text().strip()
        we = self.e_end.text().strip()
        try:
            dt.datetime.strptime(ws, "%H:%M")
            dt.datetime.strptime(we, "%H:%M")
        except ValueError:
            QMessageBox.critical(self, "Jam kerja", "Format jam harus HH:MM, mis. 08:00")
            return
        if st == "active" and not pos:
            QMessageBox.critical(self, "Jabatan", "Isi jabatan sebelum mengaktifkan.")
            return
        try:
            if current.get("isCoordinator") is True and (
                not self.cb_coordinator.isChecked()
                or self.be._team_group(current.get("position"), _get_job_section(current), current.get("division") or current.get("divisionName"))[0] != self.be._team_group(pos, job_sec, division)[0]
            ):
                ans = QMessageBox.question(self, "Konfirmasi perubahan Mandor",
                    "Anda akan mencabut atau memindahkan jabatan Mandor/Koordinator.\n"
                    "Daftar anak buah akan otomatis mengikuti Mandor yang aktif pada bagian/posisi masing-masing.\n\nLanjutkan?")
                if ans != QMessageBox.Yes:
                    return
            if self.cb_coordinator.isChecked():
                key = self.be._team_group(pos, job_sec, division)[0]
                for other_uid, other in self.employees.items():
                    if other_uid != self.sel_uid and other.get("status") == "active" and other.get("isCoordinator") is True:
                        other_key = self.be._team_group(other.get("position"), _get_job_section(other), other.get("division") or other.get("divisionName"))[0]
                        if other_key == key:
                            raise ValueError(f"Bagian/posisi ini sudah memiliki Mandor/Koordinator: {other.get('name') or other_uid}.")
                ans = QMessageBox.question(self, "Konfirmasi Mandor/Koordinator",
                    f"Tetapkan {current.get('name', 'karyawan ini')} sebagai Mandor/Koordinator?\n\n"
                    f"Posisi: {pos or '—'}\nBagian: {job_sec or '—'}\nDivisi: {division or '—'}\n\n"
                    "Seluruh karyawan aktif dengan posisi, bagian, dan divisi yang sama akan otomatis menjadi anak buah.")
                if ans != QMessageBox.Yes:
                    return
            previous_status = str(current.get("status") or "active")
            if st != previous_status and st in ("leave", "inactive", "terminated"):
                reason, ok = QInputDialog.getText(
                    self, "Riwayat status karyawan",
                    "Alasan perubahan status (wajib):"
                )
                if not ok:
                    return
                effective_date, date_ok = QInputDialog.getText(
                    self, "Tanggal berlaku status", "Tanggal berlaku (YYYY-MM-DD):",
                    text=dt.datetime.now(WIB).date().isoformat()
                )
                if not date_ok:
                    return
                self.be.save_employee_profile(
                    self.sel_uid, is_coordinator=self.cb_coordinator.isChecked(),
                    position=pos, workArea=job_sec, division=division,
                    workStart=ws, workEnd=we
                )
                self.be.change_employee_lifecycle(self.sel_uid, st, reason, effective_date=effective_date.strip())
            elif st != previous_status and previous_status in ("leave", "inactive") and st == "active":
                reason, ok = QInputDialog.getText(
                    self, "Aktifkan kembali karyawan",
                    "Alasan pengaktifan kembali (wajib):"
                )
                if not ok:
                    return
                effective_date, date_ok = QInputDialog.getText(
                    self, "Tanggal berlaku status", "Tanggal aktif kembali (YYYY-MM-DD):",
                    text=dt.datetime.now(WIB).date().isoformat()
                )
                if not date_ok:
                    return
                self.be.save_employee_profile(
                    self.sel_uid, is_coordinator=self.cb_coordinator.isChecked(),
                    position=pos, workArea=job_sec, division=division,
                    workStart=ws, workEnd=we
                )
                self.be.change_employee_lifecycle(self.sel_uid, "active", reason, effective_date=effective_date.strip())
            else:
                self.be.save_employee_profile(self.sel_uid,
                                              is_coordinator=self.cb_coordinator.isChecked(),
                                              position=pos, workArea=job_sec, division=division, status=st, workStart=ws, workEnd=we)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal menyimpan karyawan", str(exc))
            return
        self.reload_all()
        self.say("Tersimpan.")

    def reset_device(self) -> None:
        if not self.sel_uid:
            return
        ans = QMessageBox.question(
            self,
            "Reset perangkat",
            "Karyawan boleh mengikat HP baru pada absen berikutnya. Lanjutkan?",
        )
        if ans == QMessageBox.Yes:
            self.be.update_employee(self.sel_uid, deviceId="")
            self.reload_all()

    def reset_face(self) -> None:
        if not self.sel_uid:
            return
        ans = QMessageBox.question(
            self,
            "Hapus data",
            "Data karyawan & foto master dihapus; karyawan mendaftar ulang (jabatan diisi lagi).\n"
            "Riwayat kehadiran TETAP ada. Lanjutkan?",
        )
        if ans == QMessageBox.Yes:
            e = self.employees[self.sel_uid]
            try:
                self.be.delete_photos([e.get("masterPhoto") or f"master/{self.sel_uid}.jpg"])
            except Exception:
                pass
            self.be.delete_employee(self.sel_uid)
            self.sel_uid = None
            self.reload_all()

    def _build_team_monitoring(self) -> None:
        layout = self.tabs["Pengawasan Tim"].layout()
        self._add_heading(layout, "Pengawasan lapangan", "Mandor & Anak Buah",
                          "Struktur koordinator, status absensi hari ini, dan hasil verifikasi lapangan.")
        bar = QHBoxLayout()
        bar.addWidget(_make_btn("Muat ulang pengawasan", self.refresh_team_monitoring))
        bar.addStretch()
        layout.addLayout(bar)
        self.tv_team = _make_table([
            ("mandor", "Mandor / Koordinator", 170),
            ("total", "Anak Buah", 75),
            ("checked", "Sudah Absen", 85),
            ("verified", "Terverifikasi", 90),
            ("pending", "Belum Diperiksa", 100),
            ("missing", "Tidak Ditemukan", 105),
            ("members", "Daftar Anak Buah", 320),
        ], sortable=True)
        layout.addWidget(self.tv_team, stretch=1)

    def refresh_team_monitoring(self) -> None:
        if not hasattr(self, "tv_team"):
            return
        self.tv_team.setRowCount(0)
        try:
            today = dt.datetime.now(WIB).date().isoformat()
            verifications = self.be.team_verifications(today)
            attendance_by_uid = {str(row.get("uid")): row for _rid, row in self.be.attendance(today, today) if row.get("uid")}
            groups = {}
            for uid, e in self.employees.items():
                if e.get("status") != "active" or e.get("isCoordinator") is True:
                    continue
                key = self._team_group_key(e)
                manager_pair = next(((mid, m) for mid, m in self.employees.items()
                    if m.get("status") == "active" and m.get("isCoordinator") is True and self._team_group_key(m) == key), None)
                if manager_pair:
                    manager_uid, manager = manager_pair
                    groups.setdefault(manager_uid, []).append((uid, e))
            for manager_uid, members in sorted(groups.items(), key=lambda x: str(self.employees.get(x[0], {}).get("name", "")).casefold()):
                manager = self.employees.get(manager_uid, {})
                checked = 0
                verified = 0
                not_found = 0
                names = []
                for uid, e in sorted(members, key=lambda x: str(x[1].get("name", "")).casefold()):
                    names.append(str(e.get("name") or uid))
                    if uid in verifications:
                        verified += 1
                        if verifications[uid].get("status") == "not_found":
                            not_found += 1
                    if uid in attendance_by_uid and attendance_by_uid[uid].get("checkIn"):
                        checked += 1
                _set_row(self.tv_team, self.tv_team.rowCount(), [
                    manager.get("name", manager_uid), len(members), checked, verified,
                    max(0, len(members) - verified), not_found, ", ".join(names)
                ], row_id=manager_uid)
        except Exception as exc:
            self.say(f"Gagal memuat pengawasan tim: {exc}")

    def _build_attendance(self) -> None:
        layout = self.tabs["Absensi"].layout()
        self._add_heading(
            layout,
            "Riwayat absensi",
            "Absensi karyawan",
            "Waktu memakai jam server (WIB, hh:mm) dan tanggal dd-mm-yyyy. Terlambat hanya peringatan; denda dibahas HRD.",
        )
        panel, p_layout = _make_panel()

        bar = QHBoxLayout()
        today = dt.datetime.now(WIB).date()
        self.a_from = QLineEdit(today.replace(day=1).strftime("%d-%m-%Y"))
        self.a_from.setMaximumWidth(115)
        self.a_to = QLineEdit(today.strftime("%d-%m-%Y"))
        self.a_to.setMaximumWidth(115)

        bar.addWidget(QLabel("Dari", objectName="muted"))
        bar.addWidget(self.a_from)
        bar.addWidget(QLabel("s/d", objectName="muted"))
        bar.addWidget(self.a_to)
        bar.addWidget(_make_btn("Tampilkan", self.load_attendance))
        bar.addWidget(_make_btn("Ekspor Excel", self.export_excel, role="navy"))
        bar.addStretch()
        bar.addWidget(_make_btn("Foto masuk", lambda: self.photo_of("checkIn"), role="navy"))
        bar.addWidget(_make_btn("Foto pulang", lambda: self.photo_of("checkOut"), role="navy"))
        bar.addWidget(_make_btn("Peta masuk", lambda: self.map_of("checkIn"), role="navy"))
        p_layout.addLayout(bar)

        cols = [
            ("tgl", "Tanggal", 95),
            ("nama", "Nama", 150),
            ("jabatan", "Jabatan", 110),
            ("masuk", "Masuk", 60),
            ("pulang", "Pulang", 60),
            ("telat", "Telat (mnt)", 80),
            ("jarak", "Jarak (m)", 75),
            ("wajah", "Skor wajah", 80),
            ("cat", "Catatan", 260),
        ]
        self.tv_att = _make_table(cols, sortable=True)
        p_layout.addWidget(self.tv_att)
        layout.addWidget(panel, stretch=1)

    def load_attendance(self) -> None:
        self.tv_att.setRowCount(0)
        self.records = {}
        d_from = _to_backend_iso_date(self.a_from.text())
        d_to = _to_backend_iso_date(self.a_to.text())
        rows = self.be.attendance(d_from, d_to)
        for rid, r in rows:
            e = self.employees.get(r.get("uid"), {})
            ci, co = r.get("checkIn"), r.get("checkOut")
            late = late_minutes(ci["ts"], ci.get("scheduleStart") or "08:00") if ci else 0
            fl = entry_flags(ci, self.office) + [f"pulang: {x}" for x in entry_flags(co, self.office)]
            fl += [x for x in ((ci or {}).get("status"), (ci or {}).get("catatan"), (co or {}).get("catatan")) if x and x != "normal"]
            self.records[rid] = r
            _set_row(
                self.tv_att,
                self.tv_att.rowCount(),
                [
                    _fmt_date_id(r.get("date", "")),
                    r.get("name", ""),
                    e.get("position", ""),
                    hhmm(ci["ts"]) if ci else "",
                    hhmm(co["ts"]) if co else "",
                    int(late or 0),
                    round(ci.get("distanceM", 0)) if ci else 0,
                    round(ci.get("faceScore", 0), 2) if ci else 0.0,
                    ", ".join(fl),
                ],
                row_id=rid,
            )
        self.say(f"{len(rows)} catatan kehadiran.")

    def _sel_rec(self) -> dict | None:
        rid = _selected_id(self.tv_att)
        return self.records.get(rid) if rid else None

    def photo_of(self, which: str) -> None:
        r = self._sel_rec()
        if not r:
            return
        path = (r.get(which) or {}).get("photo")
        if not path:
            QMessageBox.information(self, "Foto", "Tidak ada foto.")
            return
        try:
            raw = self.be.photo(path)
        except Exception as exc:
            QMessageBox.warning(self, "Foto", f"Foto tidak tersedia (mungkin sudah dihapus otomatis).\n\n{exc}")
            return
        dlg = PhotoDialog(raw, f"{r.get('name', '')} - {_fmt_date_id(r.get('date', ''))}", self)
        self._child_windows.append(dlg)
        dlg.show()

    def map_of(self, which: str) -> None:
        r = self._sel_rec()
        if r and r.get(which):
            webbrowser.open(f"https://www.google.com/maps?q={r[which]['lat']},{r[which]['lng']}")

    def export_excel(self) -> None:
        from openpyxl import Workbook

        f_tag = _fmt_date_id(self.a_from.text())
        t_tag = _fmt_date_id(self.a_to.text())
        default_name = f"kehadiran_{f_tag}_{t_tag}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Excel", default_name, "Excel (*.xlsx)")
        if not path:
            return
        wb = Workbook()
        ws = wb.active
        ws.title = "Kehadiran"
        ws.append([self.tv_att.horizontalHeaderItem(c).text() for c in range(self.tv_att.columnCount())])
        for row_i in range(self.tv_att.rowCount()):
            ws.append([
                self.tv_att.item(row_i, col_i).text() if self.tv_att.item(row_i, col_i) else ""
                for col_i in range(self.tv_att.columnCount())
            ])
        wb.save(path)
        QMessageBox.information(self, "Ekspor", f"Tersimpan:\n{path}")

    def _build_absences(self) -> None:
        layout = self.tabs["Tidak Masuk"].layout()
        self._add_heading(
            layout,
            "Pengajuan karyawan",
            "Riwayat tidak masuk",
            "Pengajuan Tidak Masuk dan Cuti dengan rentang tanggal (dd-mm-yyyy), alasan, serta foto pendukung.",
        )
        panel, p_layout = _make_panel("Daftar pengajuan")

        bar = QHBoxLayout()
        bar.addWidget(_make_btn("Muat pengajuan", self.load_absences))
        bar.addWidget(_make_btn("Lihat lampiran", self.absence_attachment, role="navy"))
        bar.addStretch()
        bar.addWidget(_make_btn("Tolak", lambda: self.review_absence("rejected"), role="red"))
        bar.addWidget(_make_btn("Setujui", lambda: self.review_absence("approved")))
        p_layout.addLayout(bar)

        cols = [
            ("tanggal", "Tanggal", 175),
            ("nama", "Nama karyawan", 160),
            ("alasan", "Alasan", 340),
            ("status", "Status", 95),
            ("saldo", "Saldo cuti", 105),
            ("lampiran", "Foto pendukung", 200),
        ]
        self.tv_abs = _make_table(cols, sortable=True)
        p_layout.addWidget(self.tv_abs)
        layout.addWidget(panel, stretch=1)

    def load_absences(self) -> None:
        self.tv_abs.setRowCount(0)
        self.absence_rows = {}
        for rid, r in self.be.absence_requests(300):
            self.absence_rows[rid] = r
        all_requests = list(self.absence_rows.items())
        current_year = dt.datetime.now(WIB).year
        holiday_dates = {str(h.get("date")) for h in self.be.holidays(current_year) if h.get("date")}
        for rid, r in all_requests:
            emp_name = r.get("name") or self.employees.get(r.get("uid"), {}).get("name", r.get("uid", ""))
            d_start = _fmt_date_id(r.get("startDate") or r.get("date") or "")
            d_end = _fmt_date_id(r.get("endDate") or r.get("date") or "")
            date_range = d_start if d_start == d_end else f"{d_start} – {d_end}"
            reason = f"[{r.get('category', 'Tidak Masuk')}] {r.get('reason', '')}"
            balance = calculate_employee_leave_balance(
                str(r.get("uid") or ""), all_requests, year=current_year, holidays=holiday_dates
            )
            saldo_text = f"{balance['remaining']} hari (−{balance['usedApproved']} disetujui)"
            if balance["usedPending"]:
                saldo_text += f" · {balance['usedPending']} menunggu"
            _set_row(
                self.tv_abs,
                self.tv_abs.rowCount(),
                [date_range, emp_name, reason, r.get("status", "pending"), saldo_text, r.get("certificate") or "—"],
                row_id=rid,
            )
        self.say(f"{len(self.absence_rows)} pengajuan tidak masuk dimuat.")

    def review_absence(self, status: str) -> None:
        rid = _selected_id(self.tv_abs)
        if not rid:
            QMessageBox.information(self, "Pengajuan", "Pilih pengajuan terlebih dahulu.")
            return
        label = "menyetujui" if status == "approved" else "menolak"
        if QMessageBox.question(self, "Konfirmasi", f"Anda yakin {label} pengajuan tidak masuk ini?") != QMessageBox.Yes:
            return
        try:
            self.be.update_absence_status(rid, status)
            self.load_absences()
            self.refresh_overview()
            self.say("Status pengajuan diperbarui.")
        except Exception as exc:
            QMessageBox.critical(self, "Pengajuan", str(exc))

    def absence_attachment(self) -> None:
        rid = _selected_id(self.tv_abs)
        if not rid:
            QMessageBox.information(self, "Lampiran", "Pilih pengajuan terlebih dahulu.")
            return
        path = self.absence_rows.get(rid, {}).get("certificate")
        if not path:
            QMessageBox.information(self, "Lampiran", "Pengajuan ini tidak menyertakan foto pendukung.")
            return
        try:
            data = self.be.photo(path)
            suffix = ".pdf" if str(path).lower().endswith(".pdf") else ".jpg"
            fd, local_path = tempfile.mkstemp(prefix="hadiranku_lampiran_", suffix=suffix)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.startfile(local_path)
        except Exception as exc:
            QMessageBox.critical(self, "Lampiran", f"Tidak dapat membuka foto pendukung.\n\n{exc}")

    def _build_late_permissions(self) -> None:
        layout = self.tabs["Izin Terlambat"].layout()
        self._add_heading(
            layout,
            "Pengajuan karyawan",
            "Izin terlambat",
            "Pengajuan datang terlambat dari formulir terpadu. HRD memeriksa alasan dan menetapkan waktu yang diizinkan.",
        )
        panel, p_layout = _make_panel("Daftar pengajuan izin terlambat")

        bar = QHBoxLayout()
        bar.addWidget(_make_btn("Muat pengajuan", self.load_late_permissions))
        bar.addStretch()
        bar.addWidget(_make_btn("Tolak", lambda: self.review_late_permission("rejected"), role="red"))
        bar.addWidget(_make_btn("Setujui", lambda: self.review_late_permission("approved")))
        p_layout.addLayout(bar)

        cols = [
            ("tanggal", "Tanggal", 100),
            ("nama", "Nama karyawan", 160),
            ("alasan", "Alasan", 300),
            ("waktu", "Waktu diminta", 120),
            ("status", "Status", 100),
        ]
        self.tv_late = _make_table(cols, sortable=True)
        p_layout.addWidget(self.tv_late)
        layout.addWidget(panel, stretch=1)

    def load_late_permissions(self) -> None:
        self.tv_late.setRowCount(0)
        self.late_permission_rows = {}
        fetch = getattr(self.be, "late_permission_requests", None)
        for rid, r in (fetch(300) if fetch else []):
            self.late_permission_rows[rid] = r
            emp_name = r.get("name") or self.employees.get(r.get("uid"), {}).get("name", r.get("uid", ""))
            _set_row(
                self.tv_late,
                self.tv_late.rowCount(),
                [
                    _fmt_date_id(r.get("date", "")),
                    emp_name,
                    r.get("reason", ""),
                    r.get("allowedTime", r.get("requestedTime", "")),
                    r.get("status", "pending"),
                ],
                row_id=rid,
            )
        self.say(f"{len(self.late_permission_rows)} pengajuan izin terlambat dimuat.")

    def review_late_permission(self, status: str) -> None:
        rid = _selected_id(self.tv_late)
        if not rid:
            QMessageBox.information(self, "Izin terlambat", "Pilih pengajuan terlebih dahulu.")
            return
        row = self.late_permission_rows.get(rid, {})
        if row.get("status") != "pending":
            QMessageBox.information(self, "Izin terlambat", "Hanya pengajuan menunggu yang dapat diproses.")
            return
        msg = "Setujui izin terlambat ini?" if status == "approved" else "Tolak izin terlambat ini?"
        if QMessageBox.question(self, "Konfirmasi", msg) != QMessageBox.Yes:
            return
        try:
            self.be.update_late_permission_status(rid, status)
            self.load_late_permissions()
            self.say("Status izin terlambat diperbarui.")
        except Exception as exc:
            QMessageBox.critical(self, "Izin terlambat", str(exc))

    def _build_overtimes(self) -> None:
        layout = self.tabs["Lembur"].layout()
        self._add_heading(
            layout,
            "Aktivitas karyawan",
            "Lembur",
            "Persetujuan Mandor adalah keputusan final untuk anggota tim. HR hanya mengonfirmasi lembur karyawan tanpa Mandor.",
        )
        panel, p_layout = _make_panel("Daftar aktivitas lembur")

        bar = QHBoxLayout()
        bar.addWidget(_make_btn("Muat ulang", self.load_overtimes))
        bar.addWidget(_make_btn("Konfirmasi HR (karyawan mandiri)", self.confirm_selected_standalone_overtime, role="primary"))
        bar.addStretch()
        p_layout.addLayout(bar)

        cols = [
            ("tanggal", "Tanggal", 100),
            ("nama", "Nama karyawan", 160),
            ("pekerjaan", "Pekerjaan lembur", 240),
            ("mandor", "Mandor penanggung jawab", 170),
            ("akhir_pengajuan", "Target selesai", 95),
            ("mulai", "Jam mulai", 85),
            ("selesai", "Jam selesai", 85),
            ("durasi", "Durasi", 95),
            ("status", "Status pengajuan", 125),
            ("manager", "Persetujuan Mandor", 140),
        ]
        self.tv_overtime = _make_table(cols, sortable=True)
        p_layout.addWidget(self.tv_overtime)
        layout.addWidget(panel, stretch=1)

    def load_overtimes(self) -> None:
        self.tv_overtime.setRowCount(0)
        self.overtime_rows = {}

        def fmt(value) -> str:
            return value.astimezone(WIB).strftime("%H:%M") if value and hasattr(value, "astimezone") else "—"

        for rid, r in self.be.overtime_requests(500):
            self.overtime_rows[rid] = r
            start, end = r.get("startAt"), r.get("endAt")
            minutes = int(r.get("durationMinutes") or 0)
            if start and end and hasattr(start, "timestamp") and hasattr(end, "timestamp"):
                minutes = max(0, int((end - start).total_seconds() // 60))
            duration = f"{minutes // 60}j {minutes % 60}m" if end else ("Berlangsung" if start else "—")
            uid = str(r.get("uid") or "")
            emp_name = r.get("name") or self.employees.get(uid, {}).get("name", uid)
            manager_uid = str(r.get("managerUid") or "")
            manager_name = (self.employees.get(manager_uid, {}).get("name") or manager_uid or
                            ("Tanpa Mandor" if r.get("approvalRoute") == "hr_standalone" else "Belum ditetapkan"))
            status = str(r.get("status") or "unknown").lower()
            status_labels = {
                "pending": "Menunggu Mandor", "approved": "Disetujui Mandor",
                "rejected": "Ditolak Mandor", "active": "Sedang lembur",
                "completed": "Selesai · Mandor", "hr_pending": "Menunggu HR (mandiri)",
                "completed_pending_hr": "Selesai · menunggu HR", "hr_confirmed": "Dikonfirmasi HR",
                "completed_hr_confirmed": "Selesai · HR dikonfirmasi",
            }
            approval = {"pending": "Menunggu Mandor", "approved": "Final · Mandor", "rejected": "Ditolak",
                        "active": "Final · Mandor", "completed": "Final · Mandor",
                        "hr_pending": "Perlu konfirmasi HR", "completed_pending_hr": "Perlu konfirmasi HR",
                        "hr_confirmed": "Dikonfirmasi HR", "completed_hr_confirmed": "Dikonfirmasi HR"}.get(status, "—")
            requested_end = str(r.get("endTime") or "")
            if not requested_end and r.get("scheduledEndAt"):
                requested_end = fmt(r.get("scheduledEndAt"))
            _set_row(
                self.tv_overtime,
                self.tv_overtime.rowCount(),
                [
                    _fmt_date_id(r.get("date", "")),
                    emp_name,
                    r.get("reason", ""),
                    manager_name,
                    requested_end or "—",
                    fmt(start),
                    fmt(end),
                    duration,
                    status_labels.get(status, status.title()),
                    approval,
                ],
                row_id=rid,
            )
        self.say(f"{len(self.overtime_rows)} aktivitas lembur dimuat.")

    def confirm_selected_standalone_overtime(self) -> None:
        rid = _selected_id(self.tv_overtime)
        if not rid:
            QMessageBox.information(self, "Konfirmasi HR", "Pilih dahulu pengajuan lembur karyawan mandiri.")
            return
        row = self.overtime_rows.get(rid, {})
        if row.get("approvalRoute") != "hr_standalone" or row.get("status") != "completed_pending_hr":
            QMessageBox.information(self, "Konfirmasi HR", "Konfirmasi HR tersedia setelah karyawan mandiri menyelesaikan lembur dan absen pulang.")
            return
        name = row.get("name") or row.get("uid") or "Karyawan"
        if QMessageBox.question(self, "Konfirmasi lembur mandiri", f"Konfirmasi catatan lembur {name}?") != QMessageBox.Yes:
            return
        try:
            self.be.confirm_standalone_overtime(rid)
            self.load_overtimes()
            self.say(f"Lembur mandiri {name} dikonfirmasi HR.")
        except Exception as exc:
            QMessageBox.critical(self, "Konfirmasi lembur", str(exc))

    def _poll_overtime_notifications(self) -> None:
        try:
            rows = self.be.overtime_requests(500)
            changed: list[str] = []
            for rid, row in rows:
                state = (row.get("status"), str(row.get("startAt")), str(row.get("endAt")))
                previous = self._overtime_seen.get(rid)
                name = row.get("name") or self.employees.get(str(row.get("uid") or ""), {}).get("name") or row.get("uid", "Karyawan")
                if previous is None and self._overtime_poll_initialized:
                    route = row.get("approvalRoute")
                    changed.append(f"{name}: " + ("lembur mandiri menunggu konfirmasi HR" if route == "hr_standalone" else "pengajuan lembur baru, menunggu Mandor"))
                elif previous is not None and previous != state:
                    status = str(row.get("status") or "").lower()
                    event = {"approved": "pengajuan lembur disetujui Mandor",
                             "rejected": "pengajuan lembur ditolak Mandor",
                             "active": "mulai lembur",
                             "completed": "lembur selesai"}.get(status, "status lembur berubah")
                    changed.append(f"{name}: {event}")
                self._overtime_seen[rid] = state
            self._overtime_poll_initialized = True
            if changed:
                self.load_overtimes()
                QMessageBox.information(self, "Pemberitahuan Lembur", "\n".join(changed))
        except Exception as exc:
            self.say(f"Pemeriksaan pemberitahuan lembur gagal: {exc}")

    def purge(self, manual: bool) -> None:
        today = dt.datetime.now(WIB).date()
        cur = today.strftime("%Y-%m")
        purge_day = int(getattr(config, "PHOTO_PURGE_DAY", 10))
        try:
            last = self.be.last_purge()
            if today.day < purge_day:
                if manual:
                    QMessageBox.information(self, "Pembersihan", f"Belum tanggal {purge_day}.")
                return
            if last == cur and not manual:
                return
            self.say("Menghapus foto bulan lalu...")
            n = self.be.run_purge(today)
            self.say(f"Pembersihan selesai: {n} foto dihapus.")
            if manual:
                QMessageBox.information(self, "Pembersihan", f"Pembersihan {cur} selesai: {n} foto dihapus.")
        except Exception as exc:
            self.say(f"Pembersihan gagal: {exc}")
            if manual:
                QMessageBox.critical(self, "Pembersihan", str(exc))

    def reload_all(self) -> None:
        try:
            self.say("Memuat data...")
            try:
                removed = self.be.cleanup_rejections()
                if removed:
                    self.say(f"{removed} tombstone penolakan kedaluwarsa dihapus.")
            except Exception as cleanup_exc:
                self.say(f"Gagal membersihkan tombstone penolakan: {cleanup_exc}")
                QMessageBox.warning(
                    self, "Pembersihan penolakan gagal",
                    f"Tombstone penolakan kedaluwarsa belum dapat dibersihkan. Data utama tetap dimuat.\n\n{cleanup_exc}",
                )
            self.office = self.be.office()
            self.employees = self.be.employees()
            self.load_absences()
            self.load_late_permissions()
            self.refresh_applicants_tab()
            self.refresh_permission_badges()
            self.load_overtimes()
            self.refresh_employees()
            self.refresh_team_monitoring()
            self.refresh_overview()
            self.say(f"{len(self.employees)} karyawan dimuat · {dt.datetime.now(WIB):%H:%M:%S}")
        except Exception as exc:
            self.say(f"Gagal memuat: {exc}")
            QMessageBox.critical(self, "Gagal memuat data", str(exc))


def main() -> None:
    if sys.platform == "win32":  # agar taskbar tidak memakai ikon Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("com.portalbr.hr")
    app = QApplication(sys.argv)
    from ikon import ikon
    app.setApplicationName("Portal HR")
    app.setWindowIcon(ikon())  # berlaku untuk semua jendela
    app.setStyleSheet(STYLESHEET)
    try:
        from backend_appwrite import AppwriteBackend
        be = AppwriteBackend()
    except SetupError as exc:
        QMessageBox.critical(None, "Konfigurasi belum lengkap", str(exc))
        sys.exit(1)
    except Exception as exc:
        QMessageBox.critical(None, "Gagal terhubung", str(exc))
        sys.exit(1)

    win = PortalHRApp(be)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()