import base64, hashlib, json, os, re
from datetime import date, datetime, timedelta, timezone
from appwrite.client import Client
from appwrite.exception import AppwriteException
from appwrite.input_file import InputFile
from appwrite.query import Query
from appwrite.services.tables_db import TablesDB
from appwrite.services.storage import Storage
from appwrite.services.users import Users

WAJIB = {'name':120,'phone':30,'address':500,'birthDate':20,'nik':16,'birthPlace':80,'gender':20,'religion':30}

def fid(path):
    return 'f' + hashlib.sha1(path.encode()).hexdigest()[:31]

def lj(v, kosong):
    try: return json.loads(v) if v else kosong
    except ValueError: return kosong

def profil(r):
    p = {k: v for k, v in r.items() if not k.startswith('$')}
    p['education'] = lj(p.get('education'), {})
    for k in ('workHistory', 'faceEmbedding', 'workDays'):
        p[k] = lj(p.get(k), [])
    return p

import math
import uuid

KANTOR = {'lat': -7.050674, 'lng': 110.632633, 'radius': 100.0, 'akurasi': 50.0, 'wajah': 0.65, 'spoof': 1.0, 'hrContact': 'kabib.belgindo@gmail.com'}
UUID_RE = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}', re.I)

def kantor(db):
    """Lokasi dan radius yang disimpan HR (tabel dok, baris 'office'); bawaan bila belum ada."""
    k = dict(KANTOR)
    try:
        x = db.get_row('belgindo', 'dok', 'office').to_dict()
    except AppwriteException as e:
        if e.code != 404: raise
        return k
    o = lj(x.get('data', x).get('payload'), {})
    for asal, tujuan in (('lat', 'lat'), ('lng', 'lng'), ('radiusM', 'radius'), ('maxAccuracyM', 'akurasi'), ('faceThreshold', 'wajah'), ('spoofThreshold', 'spoof'), ('hrContact', 'hrContact')):
        v = o.get(asal)
        if asal == 'hrContact':
            if isinstance(v, str) and v.strip(): k[tujuan] = v.strip()
        elif fin(v) and (v > 0 or asal in ('lat', 'lng', 'faceThreshold', 'spoofThreshold')):
            k[tujuan] = float(v)
    return k

def fin(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

def menit(t):
    m = re.fullmatch(r'([01]\d|2[0-3]):([0-5]\d)', t or '')
    return int(m[1]) * 60 + int(m[2]) if m else None

def jarak(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 12742000 * math.asin(math.sqrt(h))

def label_shift(v):
    v = re.sub(r'[ _-]', '', str(v or 'normal').strip().lower())
    return 'shift1' if v in ('shift1', '1', 'pagi') else 'shift2' if v in ('shift2', '2', 'siang', 'sore') else 'normal'

def jadwal(r, tgl):
    """Jadwal harian. Aturan jam absen sama untuk semua jadwal; hanya jam mulainya yang berbeda."""
    wd, label = tgl.isoweekday(), label_shift(r.get('shiftLabel') or r.get('jadwal'))
    mulai, selesai = r.get('workStart') or '08:00', r.get('workEnd') or '16:00'
    hari = [int(x) for x in lj(r.get('workDays'), []) if str(x).isdigit()]
    if (hari and wd not in hari) or (not hari and wd == 7):
        return {'label': label, 'startTime': mulai, 'endTime': selesai, 'workDay': False}
    if label != 'normal':
        pasang = {('shift1', 0): ('06:00', '14:00'), ('shift2', 0): ('14:00', '22:00'),
                  ('shift1', 1): ('06:00', '11:30'), ('shift2', 1): ('11:30', '17:00')}[(label, int(wd == 6))]
        return {'label': label, 'startTime': pasang[0], 'endTime': pasang[1], 'workDay': True}
    return {'label': 'normal', 'startTime': mulai, 'workDay': True,
            'endTime': '16:30' if wd == 5 else '13:00' if wd == 6 else selesai}

def tingkat(mnt, mulai):
    """Bel masuk 5 menit sebelum jam mulai."""
    if mnt <= mulai - 5: return 'normal'
    if mnt <= mulai: return 'ringan'
    if mnt <= mulai + 5: return 'berat'
    return 'berat_menunggu_hr'

def baris(db, rid):
    try:
        x = db.get_row('belgindo', 'absensi', rid).to_dict()
        return x.get('data', x)
    except AppwriteException as e:
        if e.code != 404: raise
        return None

def hari_doc(rows):
    doc = {}
    for x in rows:
        info = lj(x.get('info'), {})
        e = {'ts': x['waktu'], 'scheduleStart': info.get('scheduleStart'), 'scheduleEnd': info.get('scheduleEnd'),
             'scheduleLabel': info.get('scheduleLabel'), 'lateLevel': info.get('lateLevel'), 'distanceM': info.get('distanceM')}
        doc.update(uid=x['uid'], date=x['tanggal'])
        doc['checkIn' if x['jenis'] == 'masuk' else 'checkOut'] = e
        if x['jenis'] == 'masuk':
            doc['schedule'] = {'label': e['scheduleLabel'], 'startTime': e['scheduleStart'], 'endTime': e['scheduleEnd'], 'workDay': True}
    return doc


def rowdata(x):
    return x.get('data', x) if isinstance(x, dict) else {}

def dok_get(db, key, default=None):
    try:
        x = rowdata(db.get_row('belgindo', 'dok', key).to_dict())
        return lj(x.get('payload'), default if default is not None else {})
    except AppwriteException as e:
        if e.code == 404: return default if default is not None else {}
        raise

def dok_put(db, key, value):
    data = {'payload': json.dumps(value, ensure_ascii=False), 'updatedAt': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    try:
        db.update_row('belgindo', 'dok', key, data)
    except AppwriteException as e:
        if e.code != 404: raise
        db.create_row('belgindo', 'dok', key, data)

class Reviews:
    """Keputusan HR: satu baris `dok` per pengajuan. Baris gabungan lama tetap dibaca."""
    def __init__(self, db, kind):
        self.db, self.kind, self.cache, self.old = db, kind, {}, None

    def _row_id(self, rid):
        return 'v' + hashlib.sha1(f'{self.kind}|{rid}'.encode()).hexdigest()[:31]

    def load(self, ids):
        need = {self._row_id(r): str(r) for r in ids if r and str(r) not in self.cache}
        if not need: return self
        if self.old is None: self.old = dok_get(self.db, self.kind, {})
        keys = list(need)
        for i in range(0, len(keys), 100):
            part = keys[i:i + 100]
            rows = self.db.list_rows('belgindo', 'dok', [Query.equal('$id', part), Query.limit(len(part))]).to_dict().get('rows', [])
            found = {x.get('$id'): lj(rowdata(x).get('payload'), {}) for x in rows}
            for key in part:
                self.cache[need[key]] = found.get(key) or self.old.get(need[key])
        return self

    def get(self, rid, default=None):
        self.load([rid])
        return self.cache.get(str(rid)) or default

    def set(self, rid, value):
        dok_put(self.db, self._row_id(rid), value)
        self.cache[str(rid)] = value

def waktu_wib():
    return datetime.now(timezone.utc) + timedelta(hours=7)

def valid_tanggal(v):
    try: return datetime.strptime(str(v), '%Y-%m-%d').date()
    except (TypeError, ValueError): raise ValueError('Tanggal harus berformat YYYY-MM-DD.')

def team_key(r):
    saved = str(r.get('teamGroupKey') or '').strip()
    if saved: return saved
    import unicodedata
    norm = lambda x: ' '.join(unicodedata.normalize('NFKC', str(x or '')).strip().lower().split())
    raw = '\x1f'.join([norm(r.get('position')), norm(r.get('workArea')), norm(r.get('division'))])
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()

def overtime_id(uid, tanggal):
    return hashlib.sha1(f'{uid}|{tanggal}|lembur'.encode()).hexdigest()[:32]

def rejection_doc_id(uid):
    return 'r' + hashlib.sha1(str(uid).encode('utf-8')).hexdigest()[:31]

def audit_create(db, uid, employee, action, meta):
    rid = 'a' + uuid.uuid4().hex[:31]
    db.create_row('belgindo', 'audit_log', rid, {
        'actor': uid, 'actorName': str(employee.get('name') or '')[:128], 'action': action,
        'targetUid': uid, 'fromValue': '', 'toValue': '',
        'at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'meta': json.dumps(meta, ensure_ascii=False)[:1000]
    })
    return rid

def audit_rows_for_user(db, uid, limit=100):
    try:
        out = db.list_rows('belgindo', 'audit_log', [Query.equal('targetUid', [uid]), Query.order_desc('$createdAt'), Query.limit(limit)]).to_dict()
        return [rowdata(x) | {'$id': x.get('$id')} for x in out.get('rows', [])]
    except AppwriteException as e:
        if e.code == 404: return []
        raise


def _angka(v, default=0.0):
    try:
        n = float(v)
        return n if math.isfinite(n) and n >= 0 else default
    except (TypeError, ValueError):
        return default

CUTI = ('cuti', 'leave', 'annual leave', 'cuti tahunan')

def berhak_cuti(e):
    return all(str(e.get(k) or '').strip() for k in ('position', 'workArea', 'division'))

def hari_libur(db):
    rows = db.list_rows('belgindo', 'holidays', [Query.order_desc('tanggal'), Query.limit(500)]).to_dict().get('rows', [])
    return {str(rowdata(x).get('tanggal') or '')[:10] for x in rows}

def potongan(tgl, libur):
    """0 = tidak boleh cuti (Minggu/tanggal merah)."""
    d = valid_tanggal(tgl)
    if d.isoweekday() == 7 or d.isoformat() in libur: return 0
    nempel = any((d + timedelta(days=n)).isoformat() in libur for n in (-1, 1))
    return 3 if d.isoweekday() in (1, 6) or nempel else 1

def leave_summary(db, uid, employee, year):
    """Saldo cuti hanya memakai hak/penyesuaian yang eksplisit di profil HR.
    Tidak mengarang hak cuti jika HR belum mengisinya.
    """
    libur, pending = hari_libur(db), 0
    boleh = berhak_cuti(employee)
    rows = audit_rows_for_user(db, uid, 500)
    requests = [a for a in rows if a.get('action') == 'ajukan_izin']
    reviews = Reviews(db, 'absence_reviews').load([a.get('$id') for a in requests])
    history, used = [], 0
    for a in requests:
        meta = lj(a.get('meta') or a.get('toValue'), {})
        category = str(meta.get('category') or '').strip().lower()
        if category not in ('cuti', 'leave', 'annual leave', 'cuti tahunan'):
            continue
        start = str(meta.get('startDate') or meta.get('date') or '')
        end = str(meta.get('endDate') or start)
        if not start.startswith(f'{year:04d}-') and not end.startswith(f'{year:04d}-'):
            continue
        status = reviews.get(a.get('$id'), {}).get('status', 'pending')
        biaya = max(0, potongan(start, libur) - int(meta.get('kurang') or 0)) if start.startswith(f'{year:04d}-') else 0
        days = biaya if status == 'approved' else 0
        if status == 'pending': pending += biaya
        used += days
        history.append({'id': a.get('$id') or '', 'startDate': start, 'endDate': end,
            'reason': str(meta.get('reason') or ''), 'status': status, 'days': days,
            'submittedAt': a.get('at') or ''})
    history.sort(key=lambda x: x.get('startDate') or '', reverse=True)
    hak, lebaran = (12, -6) if boleh else (0, 0)
    return {'year': year, 'entitlement': hak, 'carryIn': 0,
        'adjustment': lebaran, 'used': used, 'pending': pending, 'balance': hak + lebaran - used,
        'configured': boleh,
        'history': history}

def action_izin(db, uid, employee, d, terlambat=False):
    if employee.get('status') != 'active':
        raise ValueError('Akun karyawan belum aktif.')
    reason = str(d.get('reason') or '').strip()
    if not reason or len(reason) > 256: raise ValueError('Alasan wajib diisi (maksimal 256 karakter).')
    attachment = str(d.get('attachment') or '')[:64]
    if attachment and not re.fullmatch(r'f[0-9a-f]{31}', attachment):
        raise ValueError('ID lampiran tidak valid.')
    if attachment:
        try:
            upload_row = rowdata(db.get_row('belgindo', 'dok', 'u' + attachment[1:] if attachment.startswith('f') else 'u' + attachment).to_dict())
        except AppwriteException as e:
            if e.code == 404: raise ValueError('Lampiran tidak ditemukan atau sudah kedaluwarsa.')
            raise
        if lj(upload_row.get('payload'), {}).get('uid') != uid:
            raise ValueError('Lampiran bukan milik akun ini.')
    if terlambat:
        tanggal = valid_tanggal(d.get('date'))
        jam = str(d.get('requestedTime') or '')
        if menit(jam) is None: raise ValueError('Jam kedatangan harus berformat HH:mm.')
        meta = {'date': tanggal.isoformat(), 'startDate': tanggal.isoformat(), 'endDate': tanggal.isoformat(),
                'reason': reason, 'requestedTime': jam, 'attachment': attachment}
        action = 'ajukan_terlambat'
    else:
        mulai = valid_tanggal(d.get('startDate'))
        akhir = valid_tanggal(d.get('endDate') or d.get('startDate'))
        if akhir < mulai: raise ValueError('Tanggal akhir tidak boleh sebelum tanggal mulai.')
        category = str(d.get('category') or '').strip()[:64]
        if not category: raise ValueError('Kategori izin wajib dipilih.')
        meta = {'startDate': mulai.isoformat(), 'endDate': akhir.isoformat(), 'date': mulai.isoformat(),
                'reason': reason, 'category': category, 'attachment': attachment}
        if category.lower() == 'izin keluar sementara':
            dari, sampai = str(d.get('fromTime') or ''), str(d.get('toTime') or '')
            if menit(dari) is None or menit(sampai) is None or menit(sampai) <= menit(dari):
                raise ValueError('Jam keluar dan jam kembali tidak valid.')
            if akhir != mulai:
                raise ValueError('Izin keluar sementara hanya untuk satu hari.')
            meta.update(fromTime=dari, toTime=sampai)
        if category.lower() in CUTI:
            if akhir != mulai: raise ValueError('Cuti hanya boleh 1 tanggal per pengajuan.')
            biaya = potongan(mulai.isoformat(), hari_libur(db))
            if not biaya: raise ValueError('Tanggal tersebut hari Minggu atau tanggal merah.')
            saldo = leave_summary(db, uid, employee, mulai.year)
            if any(h['startDate'] == mulai.isoformat() and h['status'] != 'rejected' for h in saldo['history']):
                raise ValueError('Cuti pada tanggal itu sudah diajukan.')
            # Saldo habis tidak menolak: kelebihannya diputuskan HR.
            sisa = max(0, int(saldo['balance'] - saldo['pending']))
            if biaya > sisa: meta['kurang'] = biaya - sisa
        action = 'ajukan_izin'
    rid = audit_create(db, uid, employee, action, meta)
    return {'ok': True, 'id': rid, 'status': 'pending'}


def approved_late_for_date(db, uid, tanggal, actual_minute=None):
    """Honor an approved late request only through its requested arrival time."""
    rows = audit_rows_for_user(db, uid, 150)
    reviews = Reviews(db, 'late_permission_reviews').load([a.get('$id') for a in rows if a.get('action') == 'ajukan_terlambat'])
    for a in rows:
        if a.get('action') != 'ajukan_terlambat':
            continue
        meta = lj(a.get('meta') or a.get('toValue'), {})
        if meta.get('date') != tanggal or reviews.get(a.get('$id'), {}).get('status') != 'approved':
            continue
        requested = menit(meta.get('requestedTime'))
        if requested is None:
            continue
        # If actual check-in is later than the approved requested time, the approval
        # does not cover the extra delay; retain the ordinary late classification.
        if actual_minute is None or actual_minute <= requested:
            return True
    return False


def approved_early_leave_for_date(db, uid, tanggal):
    """Early-out approval is an ordinary absence request with a recognized category."""
    rows = audit_rows_for_user(db, uid, 150)
    reviews = Reviews(db, 'absence_reviews').load([a.get('$id') for a in rows if a.get('action') == 'ajukan_izin'])
    labels = ('pulang lebih cepat', 'izin pulang cepat', 'early leave')
    for a in rows:
        if a.get('action') != 'ajukan_izin':
            continue
        meta = lj(a.get('meta') or a.get('toValue'), {})
        category = str(meta.get('category') or '').strip().lower()
        if not any(x in category for x in labels):
            continue
        start = str(meta.get('startDate') or meta.get('date') or '')
        end = str(meta.get('endDate') or start)
        if start <= tanggal <= end and reviews.get(a.get('$id'), {}).get('status') == 'approved':
            return True
    return False

def overtime_rows(db, uid=None, limit=100):
    queries = [Query.equal('uid', [uid])] if uid else []
    try:
        result = db.list_rows('belgindo', 'lembur', queries + [Query.order_desc('$createdAt'), Query.limit(limit)]).to_dict()
        return [rowdata(x) | {'$id': x.get('$id')} for x in result.get('rows', [])]
    except AppwriteException as e:
        if e.code == 404: return []
        raise


def terapkan_koreksi_absen(db, uid, rows):
    """Project waktu efektif ke riwayat tanpa mengubah kolom waktu mentah absensi."""
    try:
        logs = db.list_rows('belgindo', 'audit_log', [Query.equal('targetUid', [uid]),
            Query.equal('action', ['attendance_correction_requested']), Query.order_desc('$createdAt'), Query.limit(250)]).to_dict().get('rows', [])
    except AppwriteException as e:
        if e.code == 404: return rows
        raise
    logs = [rowdata(x) | {'$id': x.get('$id')} for x in logs]
    reviews = Reviews(db, 'attendance_correction_reviews').load([x['$id'] for x in logs])
    approved = {}
    for item in logs:
        meta = lj(item.get('meta'), {})
        review = reviews.get(item.get('$id'), {})
        if review.get('status') == 'approved':
            approved[(meta.get('date'), meta.get('type'))] = review.get('correctedTime')
    out = []
    for source in rows:
        x = dict(source)
        effective = approved.get((x.get('tanggal'), x.get('jenis')))
        if effective and menit(effective) is not None:
            x['originalWaktu'] = x.get('waktu')
            x['waktu'] = f"{x.get('tanggal')}T{effective}:00+07:00"
            x['correctionStatus'] = 'approved'
        out.append(x)
    return out

def help_conversations(db):
    index = dok_get(db, 'help_index', {'conversationIds': []})
    ids = index.get('conversationIds') if isinstance(index, dict) else []
    out = []
    for cid in ids if isinstance(ids, list) else []:
        if not isinstance(cid, str) or not cid.startswith('hc'):
            continue
        value = dok_get(db, cid, {})
        if value:
            value['_id'] = cid
            out.append(value)
    return out

def help_messages_for(db, conversation):
    ids = conversation.get('messageIds') if isinstance(conversation, dict) else []
    out = []
    for mid in ids if isinstance(ids, list) else []:
        if not isinstance(mid, str) or not mid.startswith('hm'):
            continue
        value = dok_get(db, mid, {})
        if value:
            value['_id'] = mid
            out.append(value)
    out.sort(key=lambda x: x.get('createdAt') or '')
    return out

def help_is_hr(c, db, uid):
    try:
        user = Users(c).get(uid).to_dict()
    except Exception:
        return False
    email = str(user.get('email') or '').strip().lower()
    allowed = str(kantor(db).get('hrContact') or '').strip().lower()
    return bool(email and allowed and email == allowed)

def main(context):
    req, res = context.req, context.res
    uid = req.headers.get('x-appwrite-user-id')   # diisi server Appwrite
    c = Client()
    c.set_endpoint(os.environ['APPWRITE_FUNCTION_API_ENDPOINT'])
    c.set_project(os.environ['APPWRITE_FUNCTION_PROJECT_ID'])
    c.set_key(req.headers['x-appwrite-key'])
    db = TablesDB(c)
    try:
        d = json.loads(req.body_text or '{}')
        if not isinstance(d, dict):
            return res.json({'error': 'Body harus berupa objek JSON'}, 400)
        incoming = str(d.get('aksi') or d.get('action') or '').strip()
        aliases = {
            'profile': 'saya', 'get_profile': 'saya', 'office_config': 'office_config',
            'list_holidays': 'libur', 'notifications': 'pemberitahuan',
            'respond_interview': 'konfirmasi', 'register': 'daftar',
            'register_face': 'wajah', 'today': 'hariIni', 'riwayat_absen': 'riwayat',
            'absen_masuk': 'absen', 'absen_pulang': 'absen',
            'hapus_lampiran': 'bersihkan', 'delete_upload': 'bersihkan'
        }
        aksi = aliases.get(incoming, incoming)
        # Probe health hanya mengembalikan status layanan, tanpa data karyawan/PII.
        if aksi == 'health':
            try:
                db.list_rows('belgindo', 'dok', [Query.limit(1)]).to_dict()
                return res.json({'ok': True, 'service': 'api', 'database': 'ok',
                    'timestamp': datetime.now(timezone.utc).isoformat(timespec='seconds')})
            except Exception as e:
                context.error('health database probe failed: ' + type(e).__name__)
                return res.json({'ok': False, 'service': 'api', 'database': 'error',
                    'timestamp': datetime.now(timezone.utc).isoformat(timespec='seconds')}, 503)
        if not uid:
            return res.json({'error': 'Harus login'}, 401)
        if incoming == 'absen_masuk': d['type'] = 'checkIn'
        elif incoming == 'absen_pulang': d['type'] = 'checkOut'
        if aksi == 'konfirmasi' and 'jawaban' not in d: d['jawaban'] = d.get('response')
        d['aksi'] = aksi
        try:
            row = db.get_row('belgindo', 'karyawan', uid).to_dict()
        except AppwriteException as e:
            if e.code != 404: raise
            row = None

        # Pusat Bantuan: percakapan dan pesan disimpan sebagai dokumen append-only di tabel dok.
        if aksi == 'help_create':
            emp = rowdata(row) if row else {}
            if not emp or emp.get('status') != 'active':
                return res.json({'error': 'Hanya karyawan aktif yang dapat menghubungi HR.'}, 403)
            category = str(d.get('category') or 'Lainnya').strip()[:40]
            request_date = str(d.get('requestDate') or waktu_wib().date().isoformat()).strip()[:10]
            try: date.fromisoformat(request_date)
            except Exception: raise ValueError('Tanggal pengajuan tidak valid.')
            subject = str(d.get('subject') or '').strip()
            body = str(d.get('message') or '').strip()
            if not subject or not body: raise ValueError('Subjek dan isi pesan wajib diisi.')
            if len(subject) > 120 or len(body) > 4000: raise ValueError('Subjek maksimal 120 dan pesan maksimal 4.000 karakter.')
            now = waktu_wib().isoformat(timespec='seconds')
            cid = 'hc' + uuid.uuid4().hex[:30]
            mid = 'hm' + uuid.uuid4().hex[:30]
            conv = {'uid': uid, 'employeeName': str(emp.get('name') or 'Karyawan')[:128],
                    'position': str(emp.get('position') or '')[:128], 'division': str(emp.get('division') or emp.get('workArea') or '')[:128],
                    'category': category, 'subject': subject, 'requestDate': request_date, 'status': 'new', 'createdAt': now,
                    'updatedAt': now, 'lastMessageAt': now, 'lastSender': 'employee',
                    'unreadForHr': True, 'unreadForEmployee': False, 'messageCount': 1, 'messageIds': [mid]}
            dok_put(db, cid, conv)
            dok_put(db, mid, {'conversationId': cid, 'senderUid': uid, 'senderRole': 'employee',
                              'senderName': conv['employeeName'], 'message': body, 'createdAt': now})
            index = dok_get(db, 'help_index', {'conversationIds': []})
            ids = index.get('conversationIds') if isinstance(index, dict) else []
            if not isinstance(ids, list): ids = []
            ids.append(cid)
            dok_put(db, 'help_index', {'conversationIds': ids[-5000:]})
            audit_create(db, uid, emp, 'help_conversation_created', {'conversationId': cid, 'category': category, 'subject': subject})
            return res.json({'conversation': dict(conv, _id=cid)})

        if aksi == 'help_my_conversations':
            rows = [x for x in help_conversations(db) if x.get('uid') == uid]
            rows.sort(key=lambda x: x.get('lastMessageAt') or '', reverse=True)
            return res.json({'rows': rows[:200]})

        if aksi == 'help_my_messages':
            cid = str(d.get('conversationId') or '')
            conv = dok_get(db, cid, {}) if cid.startswith('hc') else {}
            if not conv or conv.get('uid') != uid: return res.json({'error': 'Percakapan tidak ditemukan.'}, 404)
            rows = help_messages_for(db, conv)
            conv['unreadForEmployee'] = False
            dok_put(db, cid, conv)
            return res.json({'rows': rows})

        if aksi == 'help_my_reply':
            cid = str(d.get('conversationId') or '')
            conv = dok_get(db, cid, {}) if cid.startswith('hc') else {}
            body = str(d.get('message') or '').strip()
            if not conv or conv.get('uid') != uid: return res.json({'error': 'Percakapan tidak ditemukan.'}, 404)
            if not body: raise ValueError('Isi pesan wajib diisi.')
            if len(body) > 4000: raise ValueError('Pesan maksimal 4.000 karakter.')
            if conv.get('status') == 'closed': return res.json({'error': 'Percakapan sudah ditutup.'}, 409)
            now = waktu_wib().isoformat(timespec='seconds')
            mid = 'hm' + uuid.uuid4().hex[:30]
            dok_put(db, mid, {'conversationId': cid, 'senderUid': uid,
                'senderRole': 'employee', 'senderName': conv.get('employeeName') or 'Karyawan', 'message': body, 'createdAt': now})
            conv.setdefault('messageIds', []).append(mid)
            conv.update(updatedAt=now, lastMessageAt=now, lastSender='employee', unreadForHr=True,
                        unreadForEmployee=False, messageCount=int(conv.get('messageCount') or 0) + 1,
                        status='waiting_hr' if conv.get('status') != 'new' else 'new')
            dok_put(db, cid, conv)
            audit_create(db, uid, rowdata(row) if row else {}, 'help_employee_reply', {'conversationId': cid})
            return res.json({'ok': True})

        if aksi.startswith('hr_help_'):
            if not help_is_hr(c, db, uid): return res.json({'error': 'Akses khusus HR.'}, 403)
            if aksi == 'hr_help_list':
                rows = help_conversations(db)
                rows.sort(key=lambda x: x.get('lastMessageAt') or '', reverse=True)
                return res.json({'rows': rows[:500]})
            cid = str(d.get('conversationId') or '')
            conv = dok_get(db, cid, {}) if cid.startswith('hc') else {}
            if not conv: return res.json({'error': 'Percakapan tidak ditemukan.'}, 404)
            if aksi == 'hr_help_messages':
                rows = help_messages_for(db, conv)
                conv['unreadForHr'] = False
                dok_put(db, cid, conv)
                return res.json({'rows': rows, 'conversation': conv})
            if aksi == 'hr_help_reply':
                body = str(d.get('message') or '').strip()
                if not body: raise ValueError('Isi balasan wajib diisi.')
                if len(body) > 4000: raise ValueError('Balasan maksimal 4.000 karakter.')
                if conv.get('status') == 'closed': return res.json({'error': 'Percakapan sudah ditutup.'}, 409)
                now = waktu_wib().isoformat(timespec='seconds')
                try:
                    hr_user = Users(c).get(uid).to_dict()
                    hr_name = str(hr_user.get('name') or hr_user.get('email') or 'HR')[:128]
                except Exception: hr_name = 'HR'
                mid = 'hm' + uuid.uuid4().hex[:30]
                dok_put(db, mid, {'conversationId': cid, 'senderUid': uid,
                    'senderRole': 'hr', 'senderName': hr_name, 'message': body, 'createdAt': now})
                conv.setdefault('messageIds', []).append(mid)
                conv.update(updatedAt=now, lastMessageAt=now, lastSender='hr', unreadForEmployee=True,
                            unreadForHr=False, messageCount=int(conv.get('messageCount') or 0) + 1,
                            status='waiting_employee')
                dok_put(db, cid, conv)
                audit_create(db, uid, {'name': hr_name}, 'help_hr_reply', {'conversationId': cid})
                return res.json({'ok': True})
            if aksi == 'hr_help_status':
                status = str(d.get('status') or '')
                if status not in ('new', 'processing', 'waiting_employee', 'waiting_hr', 'closed'):
                    raise ValueError('Status percakapan tidak valid.')
                conv.update(status=status, updatedAt=waktu_wib().isoformat(timespec='seconds'))
                dok_put(db, cid, conv)
                audit_create(db, uid, {'name': 'HR'}, 'help_status_changed', {'conversationId': cid, 'status': status})
                return res.json({'ok': True})

        # Riwayat siklus kepegawaian hanya menampilkan audit milik akun yang sedang login.
        if aksi == 'riwayat_kepegawaian':
            rows = audit_rows_for_user(db, uid, 250)
            out = []
            for audit in rows:
                if audit.get('action') != 'employee_lifecycle_change':
                    continue
                meta = lj(audit.get('meta'), {})
                out.append({
                    'from': audit.get('fromValue') or '', 'to': audit.get('toValue') or '',
                    'at': audit.get('at') or '', 'actor': audit.get('actorName') or audit.get('actor') or '',
                    'reason': meta.get('reason') or '', 'effectiveDate': meta.get('effectiveDate') or '',
                    'employeeConsent': meta.get('employeeConsent') or ''
                })
            out.sort(key=lambda x: x.get('at') or '', reverse=True)
            return res.json({'rows': out[:100]})

        # Koreksi absensi: permintaan karyawan dan keputusan HR disimpan sebagai
        # audit append-only. Waktu absensi mentah tidak pernah ditimpa.
        if aksi == 'saldo_cuti_saya':
            if not row or rowdata(row).get('status') != 'active':
                return res.json({'error': 'Hanya karyawan aktif yang dapat melihat saldo cuti.'}, 403)
            try: year = int(d.get('year') or waktu_wib().year)
            except (TypeError, ValueError): raise ValueError('Tahun cuti tidak valid.')
            if year < 2000 or year > waktu_wib().year + 1: raise ValueError('Tahun cuti di luar rentang yang diizinkan.')
            return res.json(leave_summary(db, uid, rowdata(row), year))

        if aksi == 'ajukan_koreksi_absen':
            if not row or rowdata(row).get('status') != 'active':
                return res.json({'error': 'Hanya karyawan aktif yang dapat mengajukan koreksi.'}, 403)
            tanggal = valid_tanggal(d.get('date')).isoformat()
            jenis = str(d.get('type') or '')
            jam = str(d.get('requestedTime') or '')
            alasan = str(d.get('reason') or '').strip()
            if jenis not in ('masuk', 'pulang') or menit(jam) is None or not alasan or len(alasan) > 512:
                return res.json({'error': 'Jenis, jam koreksi, dan alasan wajib diisi dengan benar.'}, 400)
            existing = audit_rows_for_user(db, uid, 250)
            reviews = Reviews(db, 'attendance_correction_reviews').load([a.get('$id') for a in existing if a.get('action') == 'attendance_correction_requested'])
            for a in existing:
                if a.get('action') == 'attendance_correction_requested':
                    m = lj(a.get('meta'), {})
                    if m.get('date') == tanggal and m.get('type') == jenis and reviews.get(a.get('$id'), {}).get('status', 'pending') == 'pending':
                        return res.json({'error': 'Masih ada pengajuan koreksi untuk jenis absensi dan tanggal tersebut.'}, 409)
            raw_rows = db.list_rows('belgindo', 'absensi', [Query.equal('uid', [uid]), Query.equal('tanggal', [tanggal]), Query.equal('jenis', [jenis]), Query.limit(1)]).to_dict().get('rows', [])
            if not raw_rows:
                return res.json({'error': 'Catatan absensi asli tidak ditemukan.'}, 404)
            original = str(rowdata(raw_rows[0]).get('waktu') or '')
            emp = rowdata(row)
            rid = 'a' + uuid.uuid4().hex[:31]
            meta = {'date': tanggal, 'type': jenis, 'originalTime': original, 'requestedTime': jam,
                    'reason': alasan, 'status': 'pending'}
            db.create_row('belgindo', 'audit_log', rid, {'actor': uid, 'actorName': str(emp.get('name') or '')[:128],
                'action': 'attendance_correction_requested', 'targetUid': uid, 'fromValue': original[:256],
                'toValue': jam, 'at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                'meta': json.dumps(meta, ensure_ascii=False)[:1000]})
            return res.json({'ok': True, 'id': rid, 'status': 'pending', 'originalTime': original, 'requestedTime': jam})

        if aksi in ('riwayat_koreksi_absen', 'hr_koreksi_absen_list', 'hr_koreksi_absen_review'):
            try:
                auth_user = Users(c).get(uid).to_dict()
            except Exception:
                auth_user = {}
            hr_email = str(kantor(db).get('hrContact') or '').strip().lower()
            is_hr = bool(hr_email and str(auth_user.get('email') or '').strip().lower() == hr_email)
            if aksi.startswith('hr_') and not is_hr:
                return res.json({'error': 'Aksi ini khusus akun HR yang terdaftar.'}, 403)
            reviews = Reviews(db, 'attendance_correction_reviews')
            if aksi == 'hr_koreksi_absen_review':
                rid = str(d.get('requestId') or '')
                decision = str(d.get('decision') or '')
                corrected = str(d.get('correctedTime') or '')
                reason_hr = str(d.get('hrReason') or '').strip()
                if not re.fullmatch(r'a[0-9a-f]{31}', rid) or decision not in ('approved', 'rejected'):
                    return res.json({'error': 'ID atau keputusan koreksi tidak valid.'}, 400)
                request = rowdata(db.get_row('belgindo', 'audit_log', rid).to_dict())
                if request.get('action') != 'attendance_correction_requested':
                    return res.json({'error': 'Pengajuan koreksi tidak ditemukan.'}, 404)
                if reviews.get(rid, {}).get('status', 'pending') != 'pending':
                    return res.json({'error': 'Pengajuan sudah diproses.'}, 409)
                meta = lj(request.get('meta'), {})
                if decision == 'approved' and menit(corrected) is None:
                    return res.json({'error': 'Jam koreksi harus berformat HH:mm.'}, 400)
                result = {'status': decision, 'correctedTime': corrected if decision == 'approved' else '',
                          'reviewedBy': uid, 'reviewedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                          'hrReason': reason_hr[:512]}
                reviews.set(rid, result)
                db.create_row('belgindo', 'audit_log', 'a' + uuid.uuid4().hex[:31], {
                    'actor': uid, 'actorName': str(auth_user.get('name') or auth_user.get('email') or 'HR')[:128],
                    'action': 'attendance_correction_' + decision, 'targetUid': request.get('targetUid') or '',
                    'fromValue': str(meta.get('originalTime') or '')[:256],
                    'toValue': corrected if decision == 'approved' else 'rejected',
                    'at': result['reviewedAt'], 'meta': json.dumps({'requestId': rid, **result, 'date': meta.get('date'), 'type': meta.get('type')}, ensure_ascii=False)[:1000]})
                return res.json({'ok': True, **result})
            if aksi == 'riwayat_koreksi_absen':
                rows = audit_rows_for_user(db, uid, 250)
            else:
                try:
                    result = db.list_rows('belgindo', 'audit_log', [Query.equal('action', ['attendance_correction_requested']), Query.order_desc('$createdAt'), Query.limit(250)]).to_dict()
                    rows = [rowdata(x) | {'$id': x.get('$id')} for x in result.get('rows', [])]
                except AppwriteException as e:
                    if e.code == 404: rows = []
                    else: raise
            out = []
            reviews.load([a.get('$id') for a in rows if a.get('action') == 'attendance_correction_requested'])
            for a in rows:
                if a.get('action') != 'attendance_correction_requested': continue
                meta = lj(a.get('meta'), {})
                if aksi == 'riwayat_koreksi_absen' or reviews.get(a.get('$id'), {}).get('status', 'pending') == 'pending':
                    out.append({'id': a.get('$id'), 'uid': a.get('targetUid'), 'employeeName': a.get('actorName'),
                        **meta, **reviews.get(a.get('$id'), {'status': 'pending'})})
            return res.json({'rows': out})

        if d.get('aksi') == 'saya':
            k = kantor(db)
            rejected = dok_get(db, rejection_doc_id(uid), {})
            expires = str(rejected.get('expiresAt') or '')
            active_rejection = rejected.get('status') == 'rejected'
            if expires:
                try: active_rejection = active_rejection and datetime.fromisoformat(expires.replace('Z', '+00:00')) > datetime.now(timezone.utc)
                except ValueError: active_rejection = False
            rejection = {'status': 'rejected', 'rejectedAt': rejected.get('rejectedAt'), 'expiresAt': expires} if active_rejection else None
            profile = profil(row.get('data', row)) if row else None
            if profile is not None:
                # Metadata pembuatan baris menjadi fallback tanggal registrasi; tidak mengubah data historis.
                profile['registeredAt'] = str(row.get('$createdAt') or row.get('createdAt') or profile.get('registeredAt') or '')
            return res.json({'profil': profile, 'penolakan': rejection,
                             'kantor': {'lat': k['lat'], 'lng': k['lng'], 'radiusM': k['radius'], 'maxAccuracyM': k['akurasi'], 'faceThreshold': k['wajah'], 'spoofThreshold': k['spoof'], 'hrContact': k['hrContact']}})
        if d.get('aksi') == 'office_config':
            k = kantor(db)
            return res.json({'office': {'lat': k['lat'], 'lng': k['lng'], 'radiusM': k['radius'], 'maxAccuracyM': k['akurasi'], 'faceThreshold': k['wajah'], 'spoofThreshold': k['spoof'], 'hrContact': k['hrContact']}})
        if d.get('aksi') in ('libur', 'pemberitahuan'):
            tabel = 'holidays' if d['aksi'] == 'libur' else 'pemberitahuan'
            if tabel == 'pemberitahuan' and (not row or row.get('data', row).get('status') != 'active'):
                return res.json({'rows': []})
            urut = Query.order_asc('tanggal') if tabel == 'holidays' else Query.order_desc('$createdAt')
            try:
                hasil = db.list_rows('belgindo', tabel, [urut, Query.limit(100 if tabel == 'holidays' else 100)]).to_dict()
            except AppwriteException as e:
                if e.code != 404: raise
                return res.json({'rows': []})
            if tabel == 'holidays':
                return res.json({'rows': [{k: x.get('data', x).get(k) or '' for k in ('tanggal', 'name', 'jenis')} for x in hasil.get('rows', [])]})
            try:
                read_result = db.list_rows('belgindo', 'notifikasi_baca', [Query.equal('uid', [uid]), Query.limit(100)]).to_dict()
                read_ids = {str(x.get('data', x).get('notificationId') or '') for x in read_result.get('rows', [])}
            except AppwriteException as e:
                if e.code != 404: raise
                read_ids = set()
            out = []
            for x in hasil.get('rows', []):
                value = x.get('data', x)
                target = str(value.get('targetUid') or '')
                if target not in ('', uid) or value.get('status') == 'archived' or value.get('archivedAt'):
                    continue
                out.append({'id': x.get('$id'), 'judul': value.get('judul') or '', 'isi': value.get('isi') or '',
                            'waktu': value.get('waktu') or '', 'kategori': value.get('kategori') or 'umum',
                            'read': x.get('$id') in read_ids})
            return res.json({'rows': out})
        if d.get('aksi') == 'tandai_notifikasi_dibaca':
            if not row: return res.json({'error': 'Akun karyawan tidak ditemukan.'}, 403)
            notification_id = str(d.get('notificationId') or '')
            if not re.fullmatch(r'n[0-9a-f]{24,30}', notification_id):
                return res.json({'error': 'ID notifikasi tidak valid.'}, 400)
            notice = rowdata(db.get_row('belgindo', 'pemberitahuan', notification_id).to_dict())
            if str(notice.get('targetUid') or '') not in ('', uid) or notice.get('status') == 'archived' or notice.get('archivedAt'):
                return res.json({'error': 'Notifikasi tidak ditemukan.'}, 404)
            rid = 'nr' + hashlib.sha1(f'{uid}|{notification_id}'.encode()).hexdigest()[:29]
            try:
                db.create_row('belgindo', 'notifikasi_baca', rid, {'notificationId': notification_id, 'uid': uid,
                    'readAt': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'readByName': str(rowdata(row).get('name') or '')[:128]})
            except AppwriteException as e:
                if e.code != 409: raise
                # Duplikasi bukti baca dianggap idempotent; data awal tetap dipertahankan.
            return res.json({'ok': True, 'read': True})
        if d.get('aksi') == 'surat_peringatan_saya':
            if not row: return res.json({'rows': []})
            try:
                hasil = db.list_rows('belgindo', 'surat_peringatan', [Query.equal('uid', [uid]), Query.order_desc('tanggalTerbit'), Query.limit(50)]).to_dict()
            except AppwriteException as e:
                if e.code == 404: return res.json({'rows': []})
                raise
            out = []
            for x in hasil.get('rows', []):
                v = x.get('data', x)
                out.append({'id': x.get('$id'), 'jenis': v.get('jenis') or '', 'nomorSurat': v.get('nomorSurat') or '',
                    'tanggalTerbit': v.get('tanggalTerbit') or '', 'alasan': v.get('alasan') or '',
                    'keterangan': v.get('keterangan') or '', 'status': v.get('status') or 'issued',
                    'retractionReason': v.get('retractionReason') or ''})
            return res.json({'rows': out})
        if aksi == 'batal_daftar':
            r = row.get('data', row) if row else {}
            if r.get('status') not in ('pending', 'invited'):
                return res.json({'error': 'Pendaftaran tidak dapat dibatalkan pada tahap ini. Periksa status terbaru.'}, 409)
            if r.get('ktpPhoto'):
                try: Storage(c).delete_file('berkas', r['ktpPhoto'])
                except AppwriteException as e:
                    if e.code != 404: raise
            db.delete_row('belgindo', 'karyawan', uid)
            try: db.delete_row('belgindo', 'dok', 'i' + hashlib.sha1(uid.encode()).hexdigest()[:31])
            except AppwriteException as e:
                if e.code != 404: context.error('Gagal menghapus alasan interview: ' + str(e)[:160])
            return res.json({'status': 'cancelled'})
        if d.get('aksi') == 'konfirmasi':
            r = row.get('data', row) if row else {}
            jawab = d.get('jawaban')
            if r.get('status') != 'invited' or jawab not in ('attending', 'cannot_attend'):
                return res.json({'error': 'Tidak ada undangan interview yang bisa dijawab'}, 400)
            if jawab == 'cannot_attend':
                alasan = str(d.get('alasan') or '').strip()
                if not 5 <= len(alasan) <= 500:
                    return res.json({'error': 'Alasan tidak dapat hadir wajib diisi (5-500 karakter).'}, 400)
                dok_put(db, 'i' + hashlib.sha1(uid.encode()).hexdigest()[:31], {'reason': alasan})
            db.update_row('belgindo', 'karyawan', uid, {'interviewResponse': jawab})
            return res.json({'interviewResponse': jawab})
        if d.get('aksi') in ('unggah', 'wajah', 'bersihkan', 'fotoSaya'):
            if not row:
                return res.json({'error': 'Belum terdaftar'}, 403)
            r, aksi = row.get('data', row), d['aksi']
            if aksi == 'fotoSaya':
                if not r.get('masterPhoto'):
                    return res.json({'url': None})
                b = Storage(c).get_file_download('berkas', r['masterPhoto'])
                return res.json({'url': 'data:image/jpeg;base64,' + base64.b64encode(b).decode()})
            path = str(d.get('path', ''))
            file_id = str(d.get('fileId') or '')
            if aksi == 'bersihkan' and file_id:
                if not re.fullmatch(r'f[0-9a-f]{31}', file_id):
                    raise ValueError('ID lampiran tidak valid.')
                try:
                    tracking = rowdata(db.get_row('belgindo', 'dok', 'u' + file_id[1:] if file_id.startswith('f') else 'u' + file_id).to_dict())
                except AppwriteException as e:
                    if e.code == 404: return res.json({'ok': True})
                    raise
                meta_upload = lj(tracking.get('payload'), {})
                if meta_upload.get('uid') != uid:
                    return res.json({'error': 'Tidak berhak menghapus lampiran ini.'}, 403)
                if r.get('masterPhoto') != file_id:
                    try: Storage(c).delete_file('berkas', file_id)
                    except AppwriteException as e:
                        if e.code != 404: raise
                try: db.delete_row('belgindo', 'dok', 'u' + file_id[1:] if file_id.startswith('f') else 'u' + file_id)
                except AppwriteException: pass
                return res.json({'ok': True})
            master_path = bool(re.fullmatch(r'master/' + re.escape(uid) + r'_[A-Za-z0-9_.-]+', path))
            attachment_path = bool(re.fullmatch(r'(?:late_permissions|absences)/[0-9]{4}-[0-9]{2}/' + re.escape(uid) + r'_[A-Za-z0-9_.-]+', path))
            if not (master_path or attachment_path) or len(path) > 120:
                raise ValueError('Path tidak valid')
            f = fid(path)
            if aksi == 'bersihkan':
                if r.get('masterPhoto') != f:
                    try: Storage(c).delete_file('berkas', f)
                    except AppwriteException as e:
                        if e.code != 404: raise
                return res.json({'ok': True})
            if aksi == 'unggah':
                if master_path:
                    try: batas = datetime.fromisoformat(r.get('faceEnrollmentUntil') or '')
                    except ValueError: batas = None
                    if r.get('status') != 'invited' or r.get('interviewResponse') != 'attending' or not batas or batas <= datetime.now(timezone.utc):
                        return res.json({'error': 'Pendaftaran wajah belum dibuka atau sudah berakhir'}, 403)
                elif r.get('status') != 'active':
                    return res.json({'error': 'Lampiran hanya dapat diunggah oleh karyawan aktif.'}, 403)
                raw = base64.b64decode(d.get('fileBase64', ''), validate=True)
                if not raw.startswith(b'\xff\xd8') or len(raw) > 2 * 1024 * 1024:
                    raise ValueError('Foto harus JPEG maksimal 2 MB')
                try:
                    Storage(c).create_file('berkas', f, InputFile.from_bytes(raw, 'wajah.jpg'))
                except AppwriteException as e:
                    if e.code != 409: raise
                try:
                    db.create_row('belgindo', 'dok', 'u' + f[1:], {'payload': json.dumps({'uid': uid, 'path': path}), 'updatedAt': datetime.now(timezone.utc).isoformat(timespec='seconds')})
                except AppwriteException as e:
                    if e.code != 409: raise
                return res.json({'fileId': f})
            if not master_path:
                return res.json({'error': 'Pendaftaran wajah memerlukan path master.'}, 400)
            try: batas = datetime.fromisoformat(r.get('faceEnrollmentUntil') or '')
            except ValueError: batas = None
            if r.get('status') != 'invited' or r.get('interviewResponse') != 'attending' or not batas or batas <= datetime.now(timezone.utc):
                return res.json({'error': 'Pendaftaran wajah belum dibuka atau sudah berakhir'}, 403)
            emb = d.get('embedding')
            if not isinstance(emb, list) or len(emb) != 576 or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and abs(x) < 1e3 for x in emb):
                raise ValueError('Templat wajah tidak valid')
            consent = str(d.get('consentVersion') or '').strip()
            if not consent or len(consent) > 20:
                raise ValueError('Versi persetujuan wajah tidak valid.')
            if not fin(d.get('spoofScore')) or d.get('spoofScore') < 0:
                raise ValueError('Skor anti-spoof pendaftaran tidak valid.')
            Storage(c).get_file('berkas', f)
            nu = datetime.now(timezone.utc).isoformat(timespec='seconds')
            db.update_row('belgindo', 'karyawan', uid, {'status': 'face_ready', 'faceEmbedding': json.dumps(emb),
                'masterPhoto': f, 'faceConsentAt': nu, 'faceConsentVersion': str(d.get('consentVersion', ''))[:20],
                'faceRegisteredAt': nu, 'spoofScoreAtRegister': str(d.get('spoofScore', ''))[:20]})
            try: db.delete_row('belgindo', 'dok', 'u' + f[1:])
            except AppwriteException: pass
            return res.json({'status': 'face_ready'})
        if d.get('aksi') in ('ajukan_izin', 'ajukan_terlambat'):
            if not row: return res.json({'error': 'Belum terdaftar'}, 403)
            return res.json(action_izin(db, uid, rowdata(row), d, d['aksi'] == 'ajukan_terlambat'))
        if d.get('aksi') == 'riwayat_izin':
            if not row: return res.json({'rows': []})
            rows = audit_rows_for_user(db, uid, 150)
            reviews_late = Reviews(db, 'late_permission_reviews').load([a.get('$id') for a in rows if a.get('action') == 'ajukan_terlambat'])
            reviews_abs = Reviews(db, 'absence_reviews').load([a.get('$id') for a in rows if a.get('action') == 'ajukan_izin'])
            out = []
            for a in rows:
                act = a.get('action')
                if act not in ('ajukan_izin', 'ajukan_terlambat'): continue
                meta = lj(a.get('meta') or a.get('toValue'), {})
                rev = (reviews_late if act == 'ajukan_terlambat' else reviews_abs).get(a.get('$id'), {})
                out.append({'$id': a.get('$id'), 'action': act, **meta, 'status': rev.get('status', 'pending')})
            return res.json({'rows': out})
        if d.get('aksi') == 'cek_izin_terlambat':
            tanggal = valid_tanggal(d.get('date')).isoformat()
            reviews = Reviews(db, 'late_permission_reviews')
            approved = False; status = 'none'
            for a in audit_rows_for_user(db, uid, 150):
                if a.get('action') != 'ajukan_terlambat': continue
                meta = lj(a.get('meta') or a.get('toValue'), {})
                if meta.get('date') == tanggal:
                    status = reviews.get(a.get('$id'), {}).get('status', 'pending')
                    approved = status == 'approved'
                    break
            return res.json({'approved': approved, 'status': status, 'date': tanggal})
        if d.get('aksi') == 'ajukan_lembur':
            if not row or rowdata(row).get('status') != 'active': return res.json({'error': 'Akun karyawan belum aktif.'}, 403)
            emp = rowdata(row); lokal = waktu_wib(); tanggal = lokal.strftime('%Y-%m-%d')
            mulai, selesai = str(d.get('start') or ''), str(d.get('end') or '')
            sm, em = menit(mulai), menit(selesai)
            note = str(d.get('note') or '').strip()
            if sm is None or em is None or em <= sm: raise ValueError('Jam mulai dan selesai lembur tidak valid.')
            if not note or len(note) > 512: raise ValueError('Alasan lembur wajib diisi (maksimal 512 karakter).')
            rid_ot = overtime_id(uid, tanggal)
            try:
                old = rowdata(db.get_row('belgindo', 'lembur', rid_ot).to_dict())
                if old.get('status') not in ('rejected', 'completed_hr_confirmed', 'cancelled'):
                    return res.json({'error': 'Pengajuan lembur hari ini sudah ada.'}, 409)
            except AppwriteException as e:
                if e.code != 404: raise
            group = team_key(emp)
            employees = db.list_rows('belgindo', 'karyawan', [Query.limit(500)]).to_dict().get('rows', [])
            has_coordinator = any(rowdata(x).get('status') == 'active' and rowdata(x).get('isCoordinator') is True and team_key(rowdata(x)) == group for x in employees)
            mandiri = not has_coordinator
            data_ot = {'uid': uid, 'name': emp.get('name', ''), 'tanggal': tanggal, 'start': mulai, 'end': selesai,
                       'status': 'hr_pending' if mandiri else 'pending_coord', 'note': note,
                       'isMandiri': mandiri, 'division': emp.get('division') or emp.get('workArea') or '', 'teamGroupKey': group}
            try: db.create_row('belgindo', 'lembur', rid_ot, data_ot)
            except AppwriteException as e:
                if e.code != 409: raise
                db.update_row('belgindo', 'lembur', rid_ot, data_ot)
            return res.json({'ok': True, 'isMandiri': mandiri, 'lembur': {'$id': rid_ot, **data_ot}})
        if d.get('aksi') == 'lembur_aktif':
            tanggal = waktu_wib().strftime('%Y-%m-%d'); rid_ot = overtime_id(uid, tanggal)
            try:
                ot = rowdata(db.get_row('belgindo', 'lembur', rid_ot).to_dict())
                if ot.get('status') in ('rejected', 'completed', 'completed_pending_hr', 'completed_hr_confirmed', 'cancelled'):
                    return res.json({'lembur': None})
                return res.json({'lembur': {'$id': rid_ot, **ot}})
            except AppwriteException as e:
                if e.code == 404: return res.json({'lembur': None})
                raise
        if d.get('aksi') == 'riwayat_lembur':
            return res.json({'rows': overtime_rows(db, uid, 100)})
        if d.get('aksi') == 'list_lembur_koordinator':
            emp = rowdata(row) if row else {}
            if emp.get('status') != 'active' or not emp.get('isCoordinator'):
                return res.json({'rows': []})
            group = team_key(emp)
            rows_ot = db.list_rows('belgindo', 'lembur', [Query.equal('status', ['pending_coord']), Query.limit(200)]).to_dict().get('rows', [])
            out = []
            for x in rows_ot:
                o = rowdata(x)
                if o.get('teamGroupKey') == group:
                    owner = {}
                    try: owner = rowdata(db.get_row('belgindo', 'karyawan', str(o.get('uid') or '')).to_dict())
                    except AppwriteException as e:
                        if e.code != 404: raise
                    out.append({'$id': x.get('$id'), '_id': x.get('$id'), **o,
                                'position': owner.get('position', ''), 'workArea': owner.get('workArea') or owner.get('division') or '',
                                'date': o.get('tanggal', ''), 'endTime': o.get('end') or '', 'reason': o.get('note') or ''})
            return res.json({'rows': out})
        if d.get('aksi') == 'konfirmasi_lembur':
            emp = rowdata(row) if row else {}
            if emp.get('status') != 'active' or not emp.get('isCoordinator'):
                return res.json({'error': 'Hanya koordinator aktif yang dapat memproses lembur.'}, 403)
            rid_ot = str(d.get('lemburId') or '')
            if not rid_ot: raise ValueError('ID lembur tidak valid.')
            ot = rowdata(db.get_row('belgindo', 'lembur', rid_ot).to_dict())
            if ot.get('status') != 'pending_coord' or ot.get('teamGroupKey') != team_key(emp):
                return res.json({'error': 'Pengajuan lembur bukan kewenangan kelompok Anda.'}, 403)
            tanggal_ot = str(ot.get('tanggal') or waktu_wib().strftime('%Y-%m-%d'))
            if baris(db, hashlib.sha1(f"{ot.get('uid')}|{tanggal_ot}|pulang".encode()).hexdigest()[:32]):
                return res.json({'error': 'Karyawan sudah absen pulang; pengajuan tidak dapat disetujui lagi.'}, 409)
            keputusan = str(d.get('keputusan') or '')
            if keputusan not in ('confirm', 'reject', 'approved', 'rejected'): raise ValueError('Keputusan lembur tidak valid.')
            status_ot = 'confirmed' if keputusan in ('confirm', 'approved') else 'rejected'
            db.update_row('belgindo', 'lembur', rid_ot, {'status': status_ot, 'approvedBy': uid, 'approvedAt': datetime.now(timezone.utc).isoformat(timespec='seconds')})
            return res.json({'ok': True, 'status': status_ot})
        if d.get('aksi') in ('register_fcm_token', 'unregister_fcm_token'):
            # Token hanya alamat pengiriman. Identitas selalu berasal dari header Appwrite.
            if not row or row.get('data', row).get('status') != 'active':
                return res.json({'error': 'Hanya akun karyawan aktif yang dapat mendaftarkan perangkat.'}, 403)
            installation_id = str(d.get('installationId') or '').strip()
            if not re.fullmatch(r'[A-Za-z0-9_-]{16,64}', installation_id):
                return res.json({'error': 'ID instalasi perangkat tidak valid.'}, 400)
            device_id = 'fc' + hashlib.sha256(f'{uid}|{installation_id}'.encode()).hexdigest()[:30]
            now_iso = datetime.now(timezone.utc).isoformat(timespec='seconds')
            try:
                existing_device = db.get_row('belgindo', 'fcm_devices', device_id).to_dict()
                existing_data = rowdata(existing_device)
                device_exists = True
            except AppwriteException as e:
                if e.code != 404: raise
                existing_data = {}
                device_exists = False
            if d.get('aksi') == 'unregister_fcm_token':
                if device_exists:
                    db.update_row('belgindo', 'fcm_devices', device_id, {
                        'active': False, 'updatedAt': now_iso, 'lastSeenAt': now_iso
                    })
                    audit_create(db, uid, rowdata(row), 'fcm_device_unregistered',
                                 {'installationId': installation_id})
                return res.json({'ok': True, 'active': False, 'stored': bool(device_exists)})
            token = str(d.get('token') or '').strip()
            if not 100 <= len(token) <= 4096 or not re.fullmatch(r'[A-Za-z0-9:_-]+', token):
                return res.json({'error': 'Token FCM tidak valid.'}, 400)
            platform = str(d.get('platform') or 'android').lower()
            if platform != 'android':
                return res.json({'error': 'Platform perangkat tidak didukung.'}, 400)
            # Satu instalasi tidak boleh tetap terdaftar pada akun lama setelah akun berganti.
            try:
                previous_devices = db.list_rows('belgindo', 'fcm_devices',
                    [Query.equal('installationId', [installation_id]), Query.limit(50)]).to_dict().get('rows', [])
            except AppwriteException as e:
                if e.code == 404: previous_devices = []
                else: raise
            for previous in previous_devices:
                previous_data = rowdata(previous)
                previous_id = str(previous.get('$id') or '')
                if previous_id and previous_id != device_id and previous_data.get('active'):
                    db.update_row('belgindo', 'fcm_devices', previous_id,
                                  {'active': False, 'updatedAt': now_iso, 'lastSeenAt': now_iso})
            app_version = str(d.get('appVersion') or '')[:32]
            values = {'uid': uid, 'installationId': installation_id, 'token': token,
                      'platform': platform, 'appVersion': app_version, 'active': True,
                      'updatedAt': now_iso, 'lastSeenAt': now_iso}
            if device_exists:
                values['createdAt'] = existing_data.get('createdAt') or now_iso
                db.update_row('belgindo', 'fcm_devices', device_id, values)
            else:
                values['createdAt'] = now_iso
                db.create_row('belgindo', 'fcm_devices', device_id, values)
            audit_create(db, uid, rowdata(row), 'fcm_device_registered',
                         {'installationId': installation_id, 'platform': platform, 'appVersion': app_version})
            return res.json({'ok': True, 'stored': True, 'active': True})
        if d.get('aksi') in ('absen', 'hariIni', 'riwayat'):
            r = row.get('data', row) if row else None
            if d['aksi'] == 'hariIni':
                tgl = (datetime.now(timezone.utc) + timedelta(hours=7)).strftime('%Y-%m-%d')
                rs = db.list_rows('belgindo', 'absensi', [Query.equal('uid', [uid]), Query.equal('tanggal', [tgl]), Query.limit(4)]).to_dict()
                raw = [x.get('data', x) for x in rs.get('rows', [])]
                return res.json({'doc': hari_doc(terapkan_koreksi_absen(db, uid, raw)) or None})
            if d['aksi'] == 'riwayat':
                # Mode tahunan untuk kalender/rekap karyawan. Ambil beberapa halaman
                # agar satu tahun penuh (masuk + pulang) tidak terpotong pada 100 baris.
                try: selected_year = int(d.get('year') or (datetime.now(timezone.utc) + timedelta(hours=7)).year)
                except (TypeError, ValueError): raise ValueError('Tahun riwayat tidak valid.')
                if selected_year < 2000 or selected_year > (datetime.now(timezone.utc) + timedelta(hours=7)).year + 1:
                    raise ValueError('Tahun riwayat di luar rentang yang diizinkan.')
                raw = []
                for offset in (0, 500, 1000):
                    rs = db.list_rows('belgindo', 'absensi', [Query.equal('uid', [uid]), Query.order_desc('$createdAt'), Query.limit(500), Query.offset(offset)]).to_dict()
                    page = [x.get('data', x) for x in rs.get('rows', [])]
                    raw.extend(x for x in page if str(x.get('tanggal') or '').startswith(f'{selected_year:04d}-'))
                    if len(page) < 500: break
                raw = terapkan_koreksi_absen(db, uid, raw)
                per = {}
                for x in raw:
                    per.setdefault(x['tanggal'], []).append(x)
                result = [hari_doc(per[k]) for k in sorted(per, reverse=True)]
                return res.json({'year': selected_year, 'riwayat': result})
            if not r or r.get('status') != 'active' or not r.get('position'):
                return res.json({'error': 'Akun karyawan belum aktif.'}, 403)
            tipe = d.get('type')
            if tipe not in ('checkIn', 'checkOut'):
                raise ValueError('Jenis absensi tidak valid.')
            jenis = 'masuk' if tipe == 'checkIn' else 'pulang'
            dev = d.get('deviceId')
            if not isinstance(dev, str) or not dev or len(dev) > 256 or (r.get('deviceId') and dev != r['deviceId']):
                return res.json({'error': 'Perangkat tidak sesuai dengan perangkat yang terdaftar. Hubungi HR.'}, 403)
            ang = [d.get(k) for k in ('lat', 'lng', 'accuracy', 'faceScore', 'spoofScore', 'startSimilarity', 'locationAgeMs', 'locationTimeMillis')]
            if not all(fin(x) for x in ang):
                raise ValueError('Data lokasi atau verifikasi wajah tidak valid.')
            lat, lng, akurasi, wajah, spoof, mulai_sim, umur, lokasi_ms = ang
            if not (-90 <= lat <= 90 and -180 <= lng <= 180 and akurasi > 0 and -1 <= wajah <= 1 and spoof >= 0 and -1 <= mulai_sim <= 1):
                raise ValueError('Koordinat, akurasi GPS, atau skor wajah tidak valid.')
            now = datetime.now(timezone.utc)
            if umur < 0 or umur > 120000 or abs(now.timestamp() * 1000 - lokasi_ms) > 180000:
                raise ValueError('Data lokasi sudah kedaluwarsa. Ambil lokasi kembali.')
            k = kantor(db)
            if akurasi > k['akurasi']:
                raise ValueError('Akurasi GPS rendah (%d m). Coba lagi di area terbuka.' % round(akurasi))
            jrk = jarak(lat, lng, k['lat'], k['lng'])
            if tipe == 'checkIn' and jrk > k['radius']:
                return res.json({'error': 'Lokasi berada %d m dari kantor, di luar radius %d m.' % (round(jrk), k['radius'])}, 403)
            if mulai_sim < 0.5:
                return res.json({'error': 'Verifikasi wajah tidak konsisten. Silakan ulangi.'}, 403)
            if spoof > k['spoof']:
                return res.json({'error': 'Gambar wajah terdeteksi tidak asli. Gunakan wajah langsung.'}, 403)
            if wajah < k['wajah']:
                return res.json({'error': 'Wajah tidak cocok dengan data terdaftar.'}, 403)
            if not isinstance(d.get('requestId'), str) or not UUID_RE.fullmatch(d['requestId']):
                raise ValueError('Identitas permintaan absensi tidak valid.')
            lokal = now + timedelta(hours=7)
            tgl, mnt = lokal.strftime('%Y-%m-%d'), lokal.hour * 60 + lokal.minute
            rid = lambda j: hashlib.sha1(f'{uid}|{tgl}|{j}'.encode()).hexdigest()[:32]
            jd = jadwal(r, lokal.date())
            masuk_row, ada = baris(db, rid('masuk')), baris(db, rid(jenis))
            if tipe == 'checkOut' and not masuk_row:
                return res.json({'error': 'Anda belum absen masuk hari ini.'}, 409)
            if ada:
                if lj(ada.get('info'), {}).get('requestId') == d['requestId']:
                    return res.json({'ok': True, 'replay': True, 'lateLevel': lj(ada.get('info'), {}).get('lateLevel', 'normal'),
                                     'timestampMillis': int(datetime.fromisoformat(ada['waktu']).timestamp() * 1000)})
                return res.json({'error': 'Anda sudah absen %s hari ini.' % jenis}, 409)
            if tipe == 'checkOut':
                m = lj(masuk_row.get('info'), {})
                if m.get('scheduleStart') and m.get('scheduleEnd'):
                    jd = {'label': m.get('scheduleLabel'), 'startTime': m['scheduleStart'], 'endTime': m['scheduleEnd'], 'workDay': True}
                akhir = menit(jd['endTime'])
                if akhir is None:
                    raise ValueError('Jadwal pulang karyawan belum valid. Hubungi HR.')
                if mnt < akhir - 5 and not approved_early_leave_for_date(db, uid, tgl):
                    return res.json({'error': 'Absen pulang aktif 5 menit sebelum pukul %s. Lebih awal dari itu memerlukan Izin Pulang Lebih Cepat.' % jd['endTime']}, 403)
                try:
                    lb = db.get_row('belgindo', 'lembur', overtime_id(uid, tgl)).to_dict()
                    lb = lb.get('data', lb)
                    sl_text = lb.get('end') or lb.get('endTime')
                    sl = menit(sl_text)
                    if lb.get('status') in ('approved', 'confirmed', 'hr_pending', 'hr_confirmed', 'submitted_hr', 'completed_pending_hr') and sl is not None and mnt < sl - 5:
                        return res.json({'error': 'Absen pulang lembur baru aktif 5 menit sebelum pukul %s.' % sl_text}, 403)
                except AppwriteException as e:
                    if e.code != 404: raise
            lvl = 'normal'
            if tipe == 'checkIn':
                if not jd['workDay']:
                    raise ValueError('Hari ini merupakan hari libur. Absensi masuk tidak tersedia.')
                ms = menit(jd['startTime'])
                if ms is None:
                    raise ValueError('Jadwal masuk karyawan belum valid. Hubungi HR.')
                lvl = tingkat(mnt, ms)
                if mnt > ms and approved_late_for_date(db, uid, tgl, mnt):
                    lvl = 'disetujui_hr'
            foto = base64.b64decode(d.get('photoBase64', ''), validate=True)
            if not foto.startswith(b'\xff\xd8\xff') or len(foto) > 2 * 1024 * 1024:
                raise ValueError('Foto absensi harus JPEG maksimal 2 MB.')
            fid_ = 'f' + rid(jenis)[:31]
            st, baru = Storage(c), True
            try:
                st.create_file('berkas', fid_, InputFile.from_bytes(foto, 'absen.jpg'))
            except AppwriteException as e:
                if e.code != 409: raise
                baru = False
            info = {'requestId': d['requestId'], 'lat': lat, 'lng': lng, 'accuracy': akurasi, 'distanceM': round(jrk, 2),
                    'faceScore': wajah, 'spoofScore': spoof, 'startSimilarity': mulai_sim, 'deviceId': dev,
                    'clientTime': d.get('clientTime'), 'locationAgeMs': umur, 'locationTimeMillis': lokasi_ms,
                    'scheduleStart': jd['startTime'], 'scheduleEnd': jd['endTime'], 'scheduleLabel': jd['label'], 'lateLevel': lvl}
            try:
                db.create_row('belgindo', 'absensi', rid(jenis), {'uid': uid, 'name': r.get('name', ''), 'tanggal': tgl,
                              'jenis': jenis, 'waktu': now.isoformat(timespec='milliseconds'), 'foto': fid_, 'info': json.dumps(info)})
            except AppwriteException as e:
                if baru: st.delete_file('berkas', fid_)
                if e.code != 409: raise
                return res.json({'error': 'Anda sudah absen %s hari ini.' % jenis}, 409)
            if not r.get('deviceId'):
                db.update_row('belgindo', 'karyawan', uid, {'deviceId': dev})
            if tipe == 'checkOut':
                try:
                    oid = overtime_id(uid, tgl)
                    ot = rowdata(db.get_row('belgindo', 'lembur', oid).to_dict())
                    if ot.get('status') == 'pending_coord':
                        db.update_row('belgindo', 'lembur', oid, {
                            'status': 'cancelled', 'cancelReason': 'Karyawan sudah absen pulang sebelum persetujuan koordinator.',
                            'submittedAt': now.isoformat(timespec='seconds')})
                    elif ot.get('status') in ('confirmed', 'hr_pending', 'submitted_hr'):
                        status_done = 'completed_pending_hr' if ot.get('isMandiri') else 'completed'
                        db.update_row('belgindo', 'lembur', oid, {'status': status_done, 'submittedAt': now.isoformat(timespec='seconds')})
                except AppwriteException as e:
                    if e.code != 404: context.error('Absen tersimpan, status lembur gagal diperbarui: ' + str(e)[:160])
            return res.json({'ok': True, 'timestampMillis': int(now.timestamp() * 1000), 'distanceM': round(jrk, 2), 'lateLevel': lvl})
        if d.get('aksi') != 'daftar':
            return res.json({'error': 'Aksi tidak dikenal'}, 400)
        if row:
            return res.json({'error': 'Akun sudah terdaftar'}, 409)
        data = {}
        for k, maks in WAJIB.items():
            v = str(d.get(k, '')).strip()
            if not v or len(v) > maks:
                raise ValueError('Isian tidak valid: ' + k)
            data[k] = v
        if not re.fullmatch(r'[0-9]{16}', data['nik']):
            raise ValueError('NIK harus 16 digit')
        if d.get('registrationConsent') is not True:
            raise ValueError('Persetujuan data wajib')
        edu, kerja = d.get('education'), d.get('workHistory', [])
        if not isinstance(edu, dict) or not isinstance(kerja, list) or len(kerja) > 3:
            raise ValueError('Pendidikan/riwayat kerja tidak valid')
        ktp = base64.b64decode(d.get('ktpBase64', ''), validate=True)
        if not ktp.startswith(b'\xff\xd8') or len(ktp) > 2*1024*1024:
            raise ValueError('Foto KTP harus JPEG maksimal 2 MB')
        data.update(email=Users(c).get(uid).email, education=json.dumps(edu),
                    workHistory=json.dumps(kerja), status='pending', position='', deviceId=str(d.get('deviceId', ''))[:80],
                    nikConfirmedMismatch=bool(d.get('nikConfirmedMismatch')),
                    registrationConsentAt=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                    ktpPhoto='ktp_' + uid[:32])
        st = Storage(c)
        baru = True
        try:
            st.create_file('berkas', data['ktpPhoto'], InputFile.from_bytes(ktp, 'ktp.jpg'))
        except AppwriteException as e:
            if e.code != 409: raise
            baru = False
        try:
            db.create_row('belgindo', 'karyawan', uid, data)
        except Exception as e:
            if baru:
                try: st.delete_file('berkas', data['ktpPhoto'])
                except Exception: context.error('Gagal membersihkan file KTP yatim: ' + str(e)[:160])
            if isinstance(e, AppwriteException) and e.code == 409:
                return res.json({'error': 'Akun atau NIK sudah terdaftar'}, 409)
            raise
        try: db.delete_row('belgindo', 'dok', rejection_doc_id(uid))
        except AppwriteException as e:
            if e.code != 404: context.error('Gagal membersihkan catatan penolakan lama: ' + str(e)[:160])
        return res.json({'status': 'pending'})
    except ValueError as e:
        return res.json({'error': str(e)}, 400)
    except Exception as e:
        context.error(str(e))
        return res.json({'error': 'Kesalahan server: ' + str(e)[:200]}, 500)
