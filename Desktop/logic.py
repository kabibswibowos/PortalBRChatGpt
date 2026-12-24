"""Logika murni (tanpa GUI) agar mudah diuji."""
import datetime as dt
import re
from urllib.parse import quote
from zoneinfo import ZoneInfo

WIB = ZoneInfo("Asia/Jakarta")
DEFAULT_OFFICE = {
    "lat": -7.050674,
    "lng": 110.632633,
    "radiusM": 100.0,
    "maxAccuracyM": 50.0,
    "faceThreshold": 0.65,
    "spoofThreshold": 1.0,
    "hrContact": "kabib.belgindo@gmail.com",
}

ANNUAL_LEAVE_QUOTA = 12
LEBARAN_LEAVE_DEDUCTION = 6
BASE_REMAINING_LEAVE = ANNUAL_LEAVE_QUOTA - LEBARAN_LEAVE_DEDUCTION  # 6

REJECTION_RETENTION_DAYS = 30
FACE_ENROLLMENT_HOURS = 2
LIFECYCLE_STATUSES = ("pending", "invited", "face_ready", "active", "leave", "inactive", "terminated")


def to_wib(ts):
    if ts is None:
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=dt.timezone.utc)
    return ts.astimezone(WIB)


def hhmm(ts):
    t = to_wib(ts)
    return t.strftime("%H:%M") if t else ""


def late_minutes(ts, work_start="08:00"):
    """Terlambat bila menit masuk > jam mulai (08:00 pas = tepat waktu)."""
    t = to_wib(ts)
    if t is None:
        return 0
    h, m = map(int, work_start.split(":"))
    diff = (t.hour * 60 + t.minute) - (h * 60 + m)
    return diff if diff > 0 else 0


def entry_flags(entry, office, tolerance_s=120):
    """Catatan untuk HRD dari satu entri checkIn/checkOut."""
    if not entry:
        return []
    flags = []
    ts, ct = entry.get("ts"), entry.get("clientTime")
    if ts is not None and ct:
        server_ms = to_wib(ts).timestamp() * 1000
        if abs(server_ms - ct) > tolerance_s * 1000:
            flags.append("jam HP tidak sinkron")
    if (entry.get("faceScore") or 1) < office["faceThreshold"]:
        flags.append("kecocokan wajah rendah")
    if (entry.get("spoofScore") or 0) > office["spoofThreshold"]:
        flags.append("dicurigai spoof")
    if (entry.get("distanceM") or 0) > office["radiusM"]:
        flags.append("di luar radius")
    return flags


def prev_months_to_clean(folders, today):
    """Folder bulan (YYYY-MM) yang boleh dihapus: sebelum bulan berjalan, dan hanya mulai tanggal 10."""
    if today.day < 10:
        return []
    cur = today.strftime("%Y-%m")
    return sorted(f for f in folders if len(f) == 7 and f < cur)


def _parse_iso_date(val):
    if isinstance(val, dt.date) and not isinstance(val, dt.datetime):
        return val
    if isinstance(val, dt.datetime):
        return val.astimezone(WIB).date() if val.tzinfo else val.date()
    if not val:
        return None
    try:
        return dt.date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def leave_deduction_for_request(req: dict, holidays: set[str] | None = None) -> tuple[int, list[str]]:
    """Hitung potongan cuti untuk 1 pengajuan cuti/tidak masuk.
    - Hari Minggu (weekday == 6): tidak boleh diambil (dicatat peringatan).
    - Hari Senin (0), Sabtu (5), atau tanggal merah: potongan 3 per tanggal.
    - Hari Selasa-Jumat normal: potongan 1 per tanggal.
    - Minggu tidak dipotong dan menghasilkan catatan peringatan.
    """
    holidays = holidays or set()
    category = str(req.get("category") or "").strip().lower()
    if category and "cuti" not in category and "tidak masuk" not in category:
        return 0, []

    start = _parse_iso_date(req.get("startDate") or req.get("date"))
    end = _parse_iso_date(req.get("endDate") or req.get("date") or start)
    if not start:
        return 1, []
    if not end or end < start:
        end = start

    notes = []
    deduction = 0

    cur = start
    while cur <= end:
        iso = cur.isoformat()
        wd = cur.weekday()  # 0=Senin, 5=Sabtu, 6=Minggu
        is_holiday = iso in holidays
        if wd == 6:
            notes.append(f"Minggu ({iso}) tidak boleh cuti")
        elif wd in (0, 5) or is_holiday:
            label = "Tanggal merah" if is_holiday else ("Senin" if wd == 0 else "Sabtu")
            deduction += 3
            notes.append(f"{label} ({iso}) -> potong 3")
        else:
            deduction += 1
            notes.append(f"Hari kerja ({iso}) -> potong 1")
        cur += dt.timedelta(days=1)

    return deduction, notes


def calculate_employee_leave_balance(
    uid: str,
    absence_requests: list[tuple[str, dict]],
    year: int | None = None,
    holidays: set[str] | None = None,
) -> dict:
    """Menghitung sisa cuti karyawan untuk tahun berjalan."""
    target_year = year or dt.datetime.now(WIB).year
    used_approved = 0
    used_pending = 0
    details = []

    for rid, req in absence_requests:
        if req.get("uid") != uid:
            continue
        status = str(req.get("status") or "pending").lower()
        if status == "rejected":
            continue
        start = _parse_iso_date(req.get("startDate") or req.get("date"))
        end = _parse_iso_date(req.get("endDate") or req.get("date") or start)
        if not start:
            continue
        if not end or end < start:
            end = start
        year_start = dt.date(target_year, 1, 1)
        year_end = dt.date(target_year, 12, 31)
        clipped_start, clipped_end = max(start, year_start), min(end, year_end)
        if clipped_end < clipped_start:
            continue
        scoped = dict(req, startDate=clipped_start.isoformat(), endDate=clipped_end.isoformat())
        ded, notes = leave_deduction_for_request(scoped, holidays=holidays)
        if status == "approved":
            used_approved += ded
        elif status == "pending":
            used_pending += ded
        details.append({"id": rid, "status": status, "deduction": ded, "notes": notes, "raw": req})

    remaining = max(0, BASE_REMAINING_LEAVE - used_approved)
    return {
        "year": target_year,
        "quotaTotal": ANNUAL_LEAVE_QUOTA,
        "lebaranDeducted": LEBARAN_LEAVE_DEDUCTION,
        "baseRemaining": BASE_REMAINING_LEAVE,
        "usedApproved": used_approved,
        "usedPending": used_pending,
        "remaining": remaining,
        "details": details,
    }


def validate_interview_schedule(interview_at, interview_note, now=None):
    """Validate and normalize a future interview timestamp and its location/note."""
    if not isinstance(interview_at, dt.datetime):
        raise ValueError("Tanggal dan waktu wawancara tidak valid.")
    note = str(interview_note or "").strip()
    if not note:
        raise ValueError("Isi lokasi atau catatan wawancara.")
    if interview_at.tzinfo is None:
        interview_at = interview_at.replace(tzinfo=WIB)
    scheduled = interview_at.astimezone(dt.timezone.utc)
    current = now or dt.datetime.now(dt.timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=dt.timezone.utc)
    if scheduled <= current.astimezone(dt.timezone.utc):
        raise ValueError("Jadwal wawancara harus berada di masa depan.")
    return scheduled


def validate_work_assignment(position, work_area, work_start, work_end):
    """Validate the required role and work hours before activating."""
    position = str(position or "").strip()
    work_area = str(work_area or "").strip()
    if not position:
        raise ValueError("Jabatan wajib diisi sebelum aktivasi.")
    normalized = {}
    for key, value, label in (("workStart", work_start, "jam masuk"), ("workEnd", work_end, "jam pulang")):
        value = str(value or "").strip()
        try:
            dt.datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError(f"Format {label} harus HH:MM, mis. 08:00.") from exc
        normalized[key] = value
    return {"position": position, "workArea": work_area, **normalized}


def whatsapp_invite_url(phone, interview_at, interview_note):
    """Build a wa.me invitation URL; never sends a message or calls an external service."""
    digits = re.sub(r"\D", "", str(phone or ""))
    if digits.startswith("00"):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    if not digits or len(digits) < 9:
        raise ValueError("Nomor WhatsApp pendaftar tidak valid.")
    if not isinstance(interview_at, dt.datetime):
        raise ValueError("Jadwal wawancara belum tersedia.")
    local_at = interview_at.replace(tzinfo=WIB) if interview_at.tzinfo is None else interview_at.astimezone(WIB)
    note = str(interview_note or "").strip()
    message = (
        "Halo, kami mengundang Anda untuk wawancara Belgindo. "
        f"Jadwal: {local_at:%d-%m-%Y} pukul {local_at:%H:%M} WIB. "
        f"Lokasi/catatan: {note}. Mohon konfirmasi kehadiran."
    )
    return f"https://wa.me/{digits}?text={quote(message, safe='')}"


def attendance_gate(current_time, has_late_permission=False, expected_time=None):
    """Return the existing app's attendance guidance state for a local time."""
    if has_late_permission and expected_time:
        h, m = map(int, expected_time.split(":"))
        return "allowed_late_permission" if current_time >= dt.time(h, m) else "wait_expected_time"
    minute = current_time.hour * 60 + current_time.minute
    start = 8 * 60
    if minute <= start - 5:
        return "normal"
    if minute < start:
        return "light_warning"
    if minute <= start + 5:
        return "heavy_warning"
    if minute <= start + 30:
        return "blocked"
    return "late_permission_required"
