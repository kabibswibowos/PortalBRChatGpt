import base64, hashlib, json, os, re
from datetime import datetime, timedelta, timezone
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
    if wd == 7 or (hari and wd not in hari):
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
        action = 'ajukan_izin'
    rid = audit_create(db, uid, employee, action, meta)
    return {'ok': True, 'id': rid, 'status': 'pending'}


def approved_late_for_date(db, uid, tanggal, actual_minute=None):
    """Honor an approved late request only through its requested arrival time."""
    reviews = dok_get(db, 'late_permission_reviews', {})
    for a in audit_rows_for_user(db, uid, 150):
        if a.get('action') != 'ajukan_terlambat':
            continue
        meta = lj(a.get('meta') or a.get('toValue'), {})
        if meta.get('date') != tanggal or reviews.get(a.get('$id'), {}).get('status') != 'approved':
            continue
        requested = menit(meta.get('requestedTime'))
        if requested is None:
            continue
        if actual_minute is None or actual_minute <= requested:
            return True
    return False


def approved_early_leave_for_date(db, uid, tanggal):
    """Early-out approval is an ordinary absence request with a recognized category."""
    reviews = dok_get(db, 'absence_reviews', {})
    labels = ('pulang lebih cepat', 'izin pulang cepat', 'early leave')
    for a in audit_rows_for_user(db, uid, 150):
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


def main(context):
    req, res = context.req, context.res
    uid = req.headers.get('x-appwrite-user-id')   # diisi server Appwrite
    if not uid:
        return res.json({'error': 'Harus login'}, 401)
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
            'cancel_registration': 'batalkan_pendaftaran', 'withdraw_registration': 'batalkan_pendaftaran',
            'register_face': 'wajah', 'today': 'hariIni', 'riwayat_absen': 'riwayat',
            'absen_masuk': 'absen', 'absen_pulang': 'absen',
            'hapus_lampiran': 'bersihkan', 'delete_upload': 'bersihkan'
        }
        aksi = aliases.get(incoming, incoming)
        if incoming == 'absen_masuk': d['type'] = 'checkIn'
        elif incoming == 'absen_pulang': d['type'] = 'checkOut'
        if aksi == 'konfirmasi' and 'jawaban' not in d: d['jawaban'] = d.get('response')
        d['aksi'] = aksi
        try:
            row = db.get_row('belgindo', 'karyawan', uid).to_dict()
        except AppwriteException as e:
            if e.code != 404: raise
            row = None
        if d.get('aksi') == 'saya':
            k = kantor(db)
            rejected = dok_get(db, rejection_doc_id(uid), {})
            expires = str(rejected.get('expiresAt') or '')
            active_rejection = rejected.get('status') == 'rejected'
            if expires:
                try: active_rejection = active_rejection and datetime.fromisoformat(expires.replace('Z', '+00:00')) > datetime.now(timezone.utc)
                except ValueError: active_rejection = False
            rejection = {'status': 'rejected', 'rejectedAt': rejected.get('rejectedAt'), 'expiresAt': expires} if active_rejection else None
            return res.json({'profil': profil(row.get('data', row)) if row else None, 'penolakan': rejection,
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
                hasil = db.list_rows('belgindo', tabel, [urut, Query.limit(100 if tabel == 'holidays' else 30)]).to_dict()
            except AppwriteException as e:
                if e.code != 404: raise
                return res.json({'rows': []})
            kunci = ('tanggal', 'name', 'jenis') if tabel == 'holidays' else ('judul', 'isi', 'waktu')
            return res.json({'rows': [{k: x.get('data', x).get(k) or '' for k in kunci} for x in hasil.get('rows', [])]})
        if d.get('aksi') == 'konfirmasi':
            r = row.get('data', row) if row else {}
            jawab = d.get('jawaban')
            if r.get('status') != 'invited' or jawab not in ('attending', 'cannot_attend'):
                return res.json({'error': 'Tidak ada undangan interview yang bisa dijawab'}, 400)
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
            reviews_late = dok_get(db, 'late_permission_reviews', {})
            reviews_abs = dok_get(db, 'absence_reviews', {})
            out = []
            for a in audit_rows_for_user(db, uid, 150):
                act = a.get('action')
                if act not in ('ajukan_izin', 'ajukan_terlambat'): continue
                meta = lj(a.get('meta') or a.get('toValue'), {})
                rev = (reviews_late if act == 'ajukan_terlambat' else reviews_abs).get(a.get('$id'), {})
                out.append({'$id': a.get('$id'), 'action': act, **meta, 'status': rev.get('status', 'pending')})
            return res.json({'rows': out})
        if d.get('aksi') == 'cek_izin_terlambat':
            tanggal = valid_tanggal(d.get('date')).isoformat()
            reviews = dok_get(db, 'late_permission_reviews', {})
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
        if d.get('aksi') == 'register_fcm_token':
            return res.json({'ok': True, 'stored': False})
        if d.get('aksi') in ('absen', 'hariIni', 'riwayat'):
            r = row.get('data', row) if row else None
            if d['aksi'] == 'hariIni':
                tgl = (datetime.now(timezone.utc) + timedelta(hours=7)).strftime('%Y-%m-%d')
                rs = db.list_rows('belgindo', 'absensi', [Query.equal('uid', [uid]), Query.equal('tanggal', [tgl]), Query.limit(4)]).to_dict()
                return res.json({'doc': hari_doc([x.get('data', x) for x in rs.get('rows', [])]) or None})
            if d['aksi'] == 'riwayat':
                rs = db.list_rows('belgindo', 'absensi', [Query.equal('uid', [uid]), Query.order_desc('$createdAt'), Query.limit(100)]).to_dict()
                per = {}
                for x in rs.get('rows', []):
                    x = x.get('data', x); per.setdefault(x['tanggal'], []).append(x)
                return res.json({'riwayat': [hari_doc(per[k]) for k in sorted(per, reverse=True)[:31]]})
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
                if mnt < akhir and not approved_early_leave_for_date(db, uid, tgl):
                    return res.json({'error': 'Absen pulang sebelum pukul %s memerlukan persetujuan Izin Pulang Lebih Cepat.' % jd['endTime']}, 403)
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
                    if e.code != 404: raise
            return res.json({'ok': True, 'timestampMillis': int(now.timestamp() * 1000), 'distanceM': round(jrk, 2), 'lateLevel': lvl})
        if d.get('aksi') == 'batalkan_pendaftaran':
            if not row:
                return res.json({'error': 'Pendaftaran tidak ditemukan.'}, 404)
            emp = rowdata(row)
            status_saat_ini = str(emp.get('status') or 'pending')
            if status_saat_ini != 'pending':
                return res.json({
                    'error': 'Pendaftaran hanya dapat dibatalkan selama masa tunggu HR (sebelum panggilan interview).'
                }, 409)
            alasan = str(d.get('reason') or 'Dibatalkan oleh pelamar selama masa tunggu HR.').strip()[:256]
            ktp_file_id = str(emp.get('ktpPhoto') or '').strip()
            audit_create(db, uid, emp, 'batalkan_pendaftaran', {
                'reason': alasan,
                'previousStatus': status_saat_ini,
                'nik': emp.get('nik', ''),
                'ktpPhoto': ktp_file_id
            })
            if ktp_file_id:
                try:
                    Storage(c).delete_file('berkas', ktp_file_id)
                except AppwriteException as e:
                    if e.code != 404:
                        context.error('Gagal menghapus file KTP saat batal daftar: ' + str(e)[:160])
            try:
                db.delete_row('belgindo', 'dok', 'u' + ktp_file_id[1:] if ktp_file_id.startswith('f') else 'u' + ktp_file_id)
            except AppwriteException:
                pass
            db.delete_row('belgindo', 'karyawan', uid)
            try:
                db.delete_row('belgindo', 'dok', rejection_doc_id(uid))
            except AppwriteException as e:
                if e.code != 404:
                    context.error('Gagal membersihkan catatan penolakan: ' + str(e)[:160])
            return res.json({'ok': True, 'status': 'cancelled'})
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
```[cite: 47]

---

### 2. `Repo_2.kt` (lengkap)

```kotlin
package com.portalbr

import android.util.Base64
import android.content.Context
import java.util.UUID
import io.appwrite.enums.OAuthProvider
import io.appwrite.exceptions.AppwriteException
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.LocalTime
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter

object Repo {
    class AppUser(val uid: String, val email: String?, val displayName: String?)
    @Volatile var user: AppUser? = null
        private set

    suspend fun loadUser(): AppUser? = try {
        val u = Api.account.get()
        AppUser(u.id, u.email, u.name).also { user = it }
    } catch (e: AppwriteException) {
        if (e.code == 401) user = null
        user
    }

    suspend fun googleSignIn(activity: androidx.activity.ComponentActivity) {
        Api.account.createOAuth2Session(activity, OAuthProvider.GOOGLE)
        loadUser()
    }

    suspend fun signOut() { try { Api.account.deleteSession("current") } finally { user = null } }

    private fun fcmInstallationId(context: Context): String {
        val prefs = context.getSharedPreferences("belgindo_push", Context.MODE_PRIVATE)
        val existing = prefs.getString("installation_id", null)
        if (!existing.isNullOrBlank()) return existing
        val created = UUID.randomUUID().toString()
        prefs.edit().putString("installation_id", created).apply()
        return created
    }

    suspend fun registerFcmToken(context: Context, token: String) {
        val installationId = fcmInstallationId(context)
        Api.call("register_fcm_token", JSONObject().put("installationId", installationId)
            .put("token", token).put("platform", "android").put("appVersion", BuildConfig.VERSION_NAME))
        context.getSharedPreferences("belgindo_push", Context.MODE_PRIVATE).edit()
            .putString("registered_token", token).apply()
    }

    suspend fun unregisterFcmToken(context: Context) {
        val installationId = fcmInstallationId(context)
        Api.call("unregister_fcm_token", JSONObject().put("installationId", installationId))
        context.getSharedPreferences("belgindo_push", Context.MODE_PRIVATE).edit()
            .remove("registered_token").apply()
    }

    private fun parseTs(v: Any?): Timestamp? = when (v) {
        is Number -> Timestamp(v.toLong())
        is String -> runCatching { Timestamp(OffsetDateTime.parse(v).toInstant().toEpochMilli()) }.getOrNull()
        else -> null
    }

    private fun jsonMap(o: JSONObject): Map<String, Any?> = jsonToAny(o) as? Map<String, Any?> ?: emptyMap()
    suspend fun holidays(year: Int): List> {
        val arr = Api.call("libur", JSONObject()).optJSONArray("rows") ?: return emptyList()
        return (0 until arr.length()).mapNotNull { i ->
            val o = arr.getJSONObject(i)
            val date = o.optString("tanggal")
            if (!date.startsWith("%04d-".format(year))) null else mapOf(
                "date" to date, "name" to o.optString("name"),
                "type" to if (o.optString("jenis") in listOf("nasional", "national")) "national" else "joint_leave"
            )
        }
    }

    suspend fun notifications(): List> {
        val arr = Api.call("pemberitahuan").optJSONArray("rows") ?: return emptyList()
        return (0 until arr.length()).map { jsonMap(arr.getJSONObject(it)) }
    }

    suspend fun markNotificationRead(notificationId: String) {
        Api.call("tandai_notifikasi_dibaca", JSONObject().put("notificationId", notificationId))
    }

    suspend fun requestAttendanceCorrection(date: String, type: String, requestedTime: String, reason: String): JSONObject =
        Api.call("ajukan_koreksi_absen", JSONObject().put("date", date).put("type", type)
            .put("requestedTime", requestedTime).put("reason", reason))

    suspend fun attendanceCorrections(): List> {
        val arr = Api.call("riwayat_koreksi_absen").optJSONArray("rows") ?: return emptyList()
        return (0 until arr.length()).map { jsonMap(arr.getJSONObject(it)) }
    }

    suspend fun warningLetters(): List> {
        val arr = Api.call("surat_peringatan_saya").optJSONArray("rows") ?: return emptyList()
        return (0 until arr.length()).map { jsonMap(arr.getJSONObject(it)) }
    }

    suspend fun bootstrap(uid: String): Triple<Employee?, OfficeConfig, RegistrationRejection?> {
        val payload = Api.call("saya")
        val profile = payload.optJSONObject("profil")?.let { Employee.from(Doc(uid, jsonMap(it))) }
        val officePayload = payload.optJSONObject("kantor")
            ?: throw ApiError("Konfigurasi kantor tidak diterima dari server.")
        val rejectPayload = payload.optJSONObject("penolakan")
        val rejection = rejectPayload?.let {
            RegistrationRejection("rejected", parseTs(it.optString("rejectedAt")), parseTs(it.optString("expiresAt")))
        }
        return Triple(profile, OfficeConfig.fromJson(officePayload), rejection)
    }

    suspend fun office(): OfficeConfig {
        val payload = Api.call("saya").optJSONObject("kantor")
            ?: throw ApiError("Konfigurasi kantor tidak diterima dari server.")
        return OfficeConfig.fromJson(payload)
    }

    suspend fun employee(uid: String): Employee? {
        val p = Api.call("saya").optJSONObject("profil") ?: return null
        return Employee.from(Doc(uid, jsonMap(p)))
    }


    suspend fun respondToInterview(response: String) {
        require(response == "attending" || response == "cannot_attend")
        Api.call("konfirmasi", JSONObject().put("jawaban", response))
    }

    suspend fun createEmployee(uid: String, data: Map<String, Any?>) {
        val payload = JSONObject(data)
        Api.call("daftar", payload)
    }

    suspend fun cancelRegistration(reason: String? = null) {
        val body = JSONObject().put(
            "reason",
            (reason?.trim().orEmpty()).ifBlank { "Dibatalkan oleh pelamar selama masa tunggu HR." }
        )
        Api.call("batalkan_pendaftaran", body)
    }

    /** Foto master diunggah dahulu, lalu embedding disimpan oleh Function Appwrite. */
    suspend fun registerFace(uid: String, embedding: List<Float>, masterPhoto: String, spoofScore: Double) {
        require(embedding.size == Employee.DIM * 3) { "Templat wajah tidak lengkap." }
        val masterStoragePath = "master/${uid}_${UUID.randomUUID()}.jpg"
        val uploaded = Api.call("unggah", JSONObject().put("path", masterStoragePath).put("fileBase64", masterPhoto))
        val fileId = uploaded.optString("fileId")
        try {
            Api.call("wajah", JSONObject()
                .put("path", masterStoragePath)
                .put("embedding", JSONArray(embedding.map { (it * 100000f).toInt() / 100000f }))
                .put("spoofScore", spoofScore)
                .put("consentVersion", Consent.VERSION))
        } catch (e: Exception) {
            if (fileId.isNotBlank()) runCatching { cleanupUnreferencedPhoto(fileId) }
            throw e
        }
    }

    suspend fun myMasterPhotoUrl(): String? = Api.call("fotoSaya").optString("url").takeIf { it.startsWith("data:image/") }
    suspend fun cleanupUnreferencedPhoto(fileId: String) {
        if (fileId.isNotBlank()) Api.call("bersihkan", JSONObject().put("fileId", fileId))
    }

    fun todayId(uid: String) = "${uid}_${LocalDate.now(Config.ZONE).toString().replace("-", "") }"
    @Volatile var lastLateLevel: String = "normal"
        private set

    private fun dayDoc(id: String, o: JSONObject?): Doc = if (o == null) Doc(id) else Doc(id, jsonMap(o))

    suspend fun today(uid: String): DocumentSnapshot = dayDoc(todayId(uid), Api.call("hariIni").optJSONObject("doc"))
    suspend fun todayServer(uid: String): DocumentSnapshot = today(uid)

    suspend fun submitAttendance(
        type: String, emp: Employee, lat: Double, lng: Double, accuracy: Double, locationAgeMs: Long,
        locationTimeMillis: Long, faceScore: Double, spoofScore: Double, startSimilarity: Double,
        deviceId: String, photoJpeg: ByteArray
    ): Timestamp {
        require(type == "checkIn" || type == "checkOut") { "Jenis absensi tidak valid." }
        require(photoJpeg.isNotEmpty() && photoJpeg.size <= 2 * 1024 * 1024) { "Ukuran foto absensi tidak valid atau terlalu besar." }
        val body = JSONObject().put("type", type).put("lat", lat).put("lng", lng).put("accuracy", accuracy)
            .put("locationAgeMs", locationAgeMs).put("locationTimeMillis", locationTimeMillis)
            .put("requestId", UUID.nameUUIDFromBytes("${emp.uid}|${type}|${LocalDate.now(Config.ZONE)}".toByteArray()).toString())
            .put("faceScore", faceScore).put("spoofScore", spoofScore).put("startSimilarity", startSimilarity)
            .put("deviceId", deviceId).put("clientTime", System.currentTimeMillis())
            .put("photoBase64", Base64.encodeToString(photoJpeg, Base64.NO_WRAP))
        val res = Api.call("absen", body)
        val ts = parseTs(res.optLong("timestampMillis").takeIf { it > 0 })
            ?: throw ApiError("Server tidak mengembalikan waktu absensi yang valid.")
        lastLateLevel = res.optString("lateLevel", "normal")
        return ts
    }

    suspend fun submitAbsence(uid: String, emp: Employee, startDate: String, endDate: String, reason: String, category: String, photoPath: String?) {
        Api.call("ajukan_izin", JSONObject().put("startDate", startDate).put("endDate", endDate)
            .put("reason", reason).put("category", category).put("attachment", photoPath ?: ""))
    }

    suspend fun submitLatePermission(uid: String, emp: Employee, date: String, reason: String, requestedTime: String, photoPath: String?) {
        Api.call("ajukan_terlambat", JSONObject().put("date", date).put("reason", reason)
            .put("requestedTime", requestedTime).put("attachment", photoPath ?: ""))
    }

    suspend fun approvedLatePermission(uid: String, date: String): DocumentSnapshot? {
        val o = Api.call("cek_izin_terlambat", JSONObject().put("date", date))
        return if (o.optBoolean("approved")) Doc(date, jsonMap(o)) else null
    }

    suspend fun activeOvertime(uid: String): DocumentSnapshot? {
        val o = Api.call("lembur_aktif").optJSONObject("lembur") ?: return null
        val m = jsonMap(o).toMutableMap()
        m["endTime"] = o.optString("end")
        m["reason"] = o.optString("note")
        m["status"] = when (o.optString("status")) {
            "pending_coord" -> "pending"
            "confirmed" -> "approved"
            else -> o.optString("status")
        }
        return Doc(o.optString("$" + "id"), m)
    }

    suspend fun startOvertime(emp: Employee, reason: String, endTime: String): String {
        val start = LocalTime.now(Config.ZONE).format(DateTimeFormatter.ofPattern("HH:mm"))
        val o = Api.call("ajukan_lembur", JSONObject().put("start", start).put("end", endTime).put("note", reason))
        return if (o.optBoolean("isMandiri")) "hr_pending" else "coord_pending"
    }


    suspend fun mandorOvertimes(): List> {
        val arr = Api.call("list_lembur_koordinator").optJSONArray("rows") ?: return emptyList()
        return (0 until arr.length()).map {
            val o = arr.getJSONObject(it)
            jsonMap(o).toMutableMap().apply {
                put("_id", o.optString("$" + "id"))
                put("endTime", o.optString("end"))
                put("reason", o.optString("note"))
                put("date", o.optString("tanggal"))
            }
        }
    }

    suspend fun reviewMandorOvertime(id: String, decision: String) {
        require(decision in setOf("confirm", "reject", "approved", "rejected"))
        val action = when (decision) { "approved" -> "confirm"; "rejected" -> "reject"; else -> decision }
        Api.call("konfirmasi_lembur", JSONObject().put("lemburId", id).put("keputusan", action))
    }

    suspend fun overtimeHistory(uid: String): List<OvertimeRecord> {
        val arr = Api.call("riwayat_lembur").optJSONArray("rows") ?: return emptyList()
        return (0 until arr.length()).map { i ->
            val o = arr.getJSONObject(i)
            val start = o.optString("start").ifBlank { null }
            val end = o.optString("end").ifBlank { null }
            val duration = runCatching { java.time.Duration.between(LocalTime.parse(start ?: "00:00"), LocalTime.parse(end ?: "00:00")).toMinutes().toInt().let { if (it < 0) it + 1440 else it } }.getOrDefault(0)
            OvertimeRecord(o.optString("$" + "id"), o.optString("tanggal"), start, end, o.optString("note"), o.optString("status"), duration)
        }
    }

    suspend fun absenceHistory(uid: String): List<AbsenceRecord> {
        val arr = Api.call("riwayat_izin").optJSONArray("rows") ?: return emptyList()
        return (0 until arr.length()).map { i -> arr.getJSONObject(i) }.filter { it.optString("action") == "ajukan_izin" }
            .map { o -> AbsenceRecord(o.optString("startDate"), o.optString("reason"), o.optString("status", "pending"), o.optString("endDate")) }
    }

    suspend fun permissionHistory(uid: String): List<PermissionRecord> {
        val arr = Api.call("riwayat_izin").optJSONArray("rows") ?: return emptyList()
        return (0 until arr.length()).map { i -> val o = arr.getJSONObject(i); PermissionRecord(o.optString("startDate"), o.optString("endDate"), o.optString("category"), o.optString("reason"), o.optString("status", "pending"), o.optString("requestedTime").ifBlank { null }) }
    }

    suspend fun history(uid: String, emp: Employee): List<DayRecord> {
        val arr = Api.call("riwayat").optJSONArray("riwayat") ?: return emptyList()
        return (0 until arr.length()).map { i ->
            val o = arr.getJSONObject(i)
            val date = o.optString("date")
            val inTs = parseTs(o.optJSONObject("checkIn")?.opt("ts"))
            val outTs = parseTs(o.optJSONObject("checkOut")?.opt("ts"))
            DayRecord(date, inTs?.let { fmt(it) }, outTs?.let { fmt(it) },
                inTs?.let { lateMinutes(it, o.optJSONObject("schedule")?.optString("startTime")?.takeIf(String::isNotBlank) ?: emp.workStart) } ?: 0)
        }
    }

    private val tf = DateTimeFormatter.ofPattern("HH:mm")
    fun fmt(t: Timestamp): String = t.toDate().toInstant().atZone(Config.ZONE).toLocalTime().format(tf)

    fun lateMinutes(t: Timestamp, workStart: String): Int {
        val start = LocalTime.parse(workStart)
        val at = t.toDate().toInstant().atZone(Config.ZONE).toLocalTime().withSecond(0).withNano(0)
        val diff = java.time.Duration.between(start, at).toMinutes().toInt()
        return if (diff > 0) diff else 0
    }
}
```[cite: 40]

---

### 3. `MainActivity_2.kt` (lengkap)

```kotlin
package com.portalbr

import android.Manifest
import android.app.Activity
import android.app.DatePickerDialog
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.io.ByteArrayOutputStream
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.core.view.WindowCompat
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.background
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.res.painterResource
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.layout.ContentScale
import coil.compose.AsyncImage
import com.google.zxing.BarcodeFormat
import com.google.zxing.qrcode.QRCodeWriter
import androidx.compose.ui.draw.clip
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.credentials.ClearCredentialStateRequest
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.tasks.await
import java.time.LocalDate
import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.roundToInt

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Api.init(applicationContext)
        PushMessaging.initialize(applicationContext)
        WindowCompat.setDecorFitsSystemWindows(window, false)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            window.statusBarColor = android.graphics.Color.rgb(248, 247, 242)
            window.navigationBarColor = android.graphics.Color.rgb(248, 247, 242)
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            @Suppress("DEPRECATION")
            window.decorView.systemUiVisibility = android.view.View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            @Suppress("DEPRECATION")
            window.decorView.systemUiVisibility = window.decorView.systemUiVisibility or android.view.View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
        }
        setContent { MaterialTheme { Surface(Modifier.fillMaxSize().statusBarsPadding()) { AppRoot(this) } } }
    }
}

private enum class Mode { REGISTER, CHECK_IN, CHECK_OUT }
private data class PendingLocation(
    val location: android.location.Location,
    val distanceM: Double
)
private sealed interface Screen {
    data object Loading : Screen
    data object Login : Screen
    data object Register : Screen
    data class Pending(val emp: Employee) : Screen
    data class Invited(val emp: Employee) : Screen
    data class FaceReady(val emp: Employee) : Screen
    data class Rejected(val rejection: RegistrationRejection) : Screen
    data class Home(val emp: Employee) : Screen
}

private fun needed(): Array<String> = buildList {
    add(Manifest.permission.CAMERA); add(Manifest.permission.ACCESS_FINE_LOCATION); add(Manifest.permission.ACCESS_COARSE_LOCATION)
    if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
}.toTypedArray()

private fun hasCore(ctx: Context) = listOf(Manifest.permission.CAMERA, Manifest.permission.ACCESS_FINE_LOCATION)
    .all { ContextCompat.checkSelfPermission(ctx, it) == PackageManager.PERMISSION_GRANTED }

@Composable
private fun AppRoot(activity: Activity) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val engine = remember { FaceEngine(ctx) }
    androidx.activity.compose.BackHandler {
        ctx.startActivity(android.content.Intent(android.content.Intent.ACTION_MAIN)
            .addCategory(android.content.Intent.CATEGORY_HOME)
            .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    var guard by remember { mutableStateOf(SecurityGuard.check(ctx)) }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { guard = SecurityGuard.check(ctx) }
    LaunchedEffect(Unit) { while (true) { delay(3000); guard = SecurityGuard.check(ctx) } }

    var permsOk by remember { mutableStateOf(hasCore(ctx)) }
    val permLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { permsOk = hasCore(ctx) }
    LaunchedEffect(Unit) { if (!permsOk) permLauncher.launch(needed()) }

    if (!guard.ok) {
        Centered("Aplikasi Tidak Dapat Berjalan", guard.message()) {
            OutlinedButton({
                scope.launch {
                    runCatching { Geo.currentLocation(ctx) }
                    guard = SecurityGuard.check(ctx)
                }
            }) { Text("Periksa lagi") }
        }
        return
    }
    if (!permsOk) { Centered("Izin Diperlukan", "Aplikasi membutuhkan izin Kamera dan Lokasi untuk absensi.") { Button({ permLauncher.launch(needed()) }) { Text("Berikan izin") } }; return }

    var screen by remember { mutableStateOf<Screen>(Screen.Loading) }
    var office by remember { mutableStateOf(OfficeConfig()) }
    var capture by remember { mutableStateOf<Mode?>(null) }
    var busy by remember { mutableStateOf(false) }
    var refreshing by remember { mutableStateOf(false) }
    var notice by remember { mutableStateOf<String?>(null) }
    var floatingNotice by remember { mutableStateOf<String?>(null) }
    val floatingSnackbar = remember { SnackbarHostState() }
    LaunchedEffect(floatingNotice) {
        val message = floatingNotice
        if (message != null) {
            floatingSnackbar.showSnackbar(message, withDismissAction = true, duration = SnackbarDuration.Long)
            floatingNotice = null
        }
    }
    var today by remember { mutableStateOf<DocumentSnapshot?>(null) }
    var history by remember { mutableStateOf<List<DayRecord>>(emptyList()) }
    var permissionHistory by remember { mutableStateOf<List<PermissionRecord>>(emptyList()) }
    var overtimeHistory by remember { mutableStateOf<List<OvertimeRecord>>(emptyList()) }
    var overtimeToday by remember { mutableStateOf<DocumentSnapshot?>(null) }
    var pendingLoc by remember { mutableStateOf<PendingLocation?>(null) }
    var draft by remember { mutableStateOf(Draft()) }
    var showFaceConsent by remember { mutableStateOf(false) }
    var showCancelRegistration by remember { mutableStateOf(false) }
    var cancelReason by remember { mutableStateOf("") }
    var ktpRaw by remember { mutableStateOf("") }
    var ktpImage by remember { mutableStateOf<Bitmap?>(null) }
    var ktpBusy by remember { mutableStateOf(false) }
    var ktpWarnings by remember { mutableStateOf<List<String>>(emptyList()) }

    fun onKtpPicked(bmp: Bitmap) = scope.launch {
        ktpBusy = true
        try {
            val res = KtpScanner.scan(bmp)
            val k = res.data
            ktpImage = res.upright
            ktpWarnings = k.warnings
            ktpRaw = res.rawText
            draft = draft.copy(
                nik = k.nik.ifBlank { draft.nik },
                name = if (k.name.isNotBlank()) NameFmt.title(k.name) else draft.name,
                birthPlace = k.birthPlace.ifBlank { draft.birthPlace },
                birth = if (k.birthDate.isNotBlank()) k.birthDate.replace('-', '/') else draft.birth,
                gender = k.gender.ifBlank { draft.gender },
                religion = k.religion.ifBlank { draft.religion },
                address = k.addressBlock().ifBlank { draft.address },
                nikConfirmed = false
            )
        } catch (e: Exception) {
            ktpImage = bmp
            ktpWarnings = listOf("Gagal membaca KTP otomatis (${e.message}). Isi data secara manual.")
        } finally { ktpBusy = false }
    }

    suspend fun loadHome(emp: Employee) {
        try {
            today = Repo.today(emp.uid)
            Reminders.syncFromServer(ctx, today?.get("checkIn") != null, today?.get("checkOut") != null)
            history = Repo.history(emp.uid, emp)
            permissionHistory = Repo.permissionHistory(emp.uid)
            overtimeHistory = Repo.overtimeHistory(emp.uid)
            overtimeToday = Repo.activeOvertime(emp.uid)
        } catch (_: Exception) { }
    }

    suspend fun refresh() {
        if (refreshing) return
        refreshing = true
        try {
            val u = Repo.loadUser()
            if (u == null) { screen = Screen.Login; return }
            try {
                val (e, officeConfig, rejection) = Repo.bootstrap(u.uid)
                office = officeConfig
                Reminders.setUid(ctx, u.uid)
                when {
                    rejection != null -> screen = Screen.Rejected(rejection)
                    e == null -> { draft = draft.copy(name = draft.name.ifBlank { u.displayName ?: "" }); screen = Screen.Register }
                    e.status == "pending" -> screen = Screen.Pending(e)
                    e.status == "invited" -> screen = Screen.Invited(e)
                    e.status == "face_ready" -> screen = Screen.FaceReady(e)
                    !e.active -> screen = Screen.Pending(e)
                    else -> { Reminders.saveSchedule(ctx, e.workStart, e.workEnd, e.shiftLabel, e.workDays); PushMessaging.sync(ctx); loadHome(e); screen = Screen.Home(e) }
                }
            } catch (e: Exception) {
                notice = "Gagal memperbarui data dari server: ${e.message ?: "periksa koneksi internet lalu coba muat ulang."}"
            }
        } finally {
            refreshing = false
        }
    }
    LaunchedEffect(Unit) { refresh() }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { scope.launch { refresh() } }
    LaunchedEffect(screen) {
        if (screen is Screen.Pending || screen is Screen.Invited || screen is Screen.FaceReady || screen is Screen.Rejected) {
            while (true) {
                delay(15_000)
                if (screen is Screen.Pending || screen is Screen.Invited || screen is Screen.FaceReady || screen is Screen.Rejected) refresh()
                else break
            }
        }
    }

    fun androidId() = Settings.Secure.getString(ctx.contentResolver, Settings.Secure.ANDROID_ID) ?: ""

    fun signOut() = scope.launch {
        try { PushMessaging.unregister(ctx) } catch (_: Exception) { }
        try { Repo.signOut() } catch (_: Exception) { }
        try { CredentialManager.create(ctx).clearCredentialState(ClearCredentialStateRequest()) } catch (_: Exception) { }
        Reminders.clear(ctx); Reminders.setUid(ctx, null)
        screen = Screen.Login
    }

    fun googleSignIn() = scope.launch {
        busy = true
        try {
            Repo.googleSignIn(activity as androidx.activity.ComponentActivity)
            refresh()
        } catch (e: Exception) { notice = "Login Google gagal: ${e.message}" }
        busy = false
    }

    fun submitRegistration() = scope.launch {
        val u = Repo.user ?: return@launch
        val ktp = ktpImage
        if (ktp == null) { notice = "Foto KTP belum ada. Kembali ke formulir dan pilih atau ambil foto KTP."; return@launch }
        busy = true
        try {
            Repo.createEmployee(u.uid, mapOf(
                "name" to NameFmt.title(draft.name.trim()), "email" to (u.email ?: ""), "phone" to draft.phone.trim(),
                "address" to draft.address.trim(), "birthDate" to (validBirth(draft.birth) ?: draft.birth.trim()),
                "nik" to draft.nik.trim(), "birthPlace" to draft.birthPlace.trim(), "gender" to draft.gender,
                "religion" to draft.religion.trim(), "nikConfirmedMismatch" to draft.nikConfirmed,
                "education" to mapOf("level" to draft.educationLevel.trim(), "schoolName" to draft.schoolName.trim(), "schoolCity" to draft.schoolCity.trim(), "graduationYear" to draft.graduationYear.trim()),
                "workHistory" to listOf(
                    mapOf("company" to draft.work1Company.trim(), "position" to draft.work1Position.trim(), "duration" to draft.work1Duration.trim(), "exitYear" to draft.work1ExitYear.trim(), "reason" to draft.work1Reason.trim()),
                    mapOf("company" to draft.work2Company.trim(), "position" to draft.work2Position.trim(), "duration" to draft.work2Duration.trim(), "exitYear" to draft.work2ExitYear.trim(), "reason" to draft.work2Reason.trim()),
                    mapOf("company" to draft.work3Company.trim(), "position" to draft.work3Position.trim(), "duration" to draft.work3Duration.trim(), "exitYear" to draft.work3ExitYear.trim(), "reason" to draft.work3Reason.trim())
                ).filter { row -> row.values.any { it.toString().isNotBlank() } },
                "registrationConsent" to draft.registrationConsent,
                "ktpBase64" to android.util.Base64.encodeToString(PhotoStorage.toJpeg(ktp, 1280, 80), android.util.Base64.NO_WRAP), "position" to "", "status" to "pending",
                "workStart" to "08:00", "workEnd" to "16:00", "deviceId" to androidId()
            ))
            ktpImage = null
            ktpRaw = ""
            draft = Draft()
            refresh()
            notice = "Pendaftaran berhasil dikirim untuk diperiksa HR. Belum ada data biometrik wajah yang diambil. Tunggu kabar HR mengenai tahap selanjutnya."
        } catch (e: Exception) {
            notice = "Pendaftaran gagal dikirim. Silakan periksa koneksi dan coba kembali."
        } finally { busy = false }
    }

    fun cancelRegistration() = scope.launch {
        showCancelRegistration = false
        busy = true
        try {
            Repo.cancelRegistration(cancelReason)
            cancelReason = ""
            draft = Draft()
            ktpImage = null
            ktpRaw = ""
            ktpWarnings = emptyList()
            refresh()
            notice = "Pendaftaran berhasil dibatalkan. Data pendaftaran dan foto KTP Anda telah dihapus."
        } catch (e: Exception) {
            notice = "Gagal membatalkan pendaftaran: ${e.message ?: "silakan coba kembali."}"
        } finally { busy = false }
    }

    fun confirmFaceConsent() = scope.launch {
        showFaceConsent = false
        val uid = Repo.user?.uid ?: return@launch
        busy = true
        try {
            val latest = Repo.employee(uid)
            val until = latest?.faceEnrollmentUntil?.toDate()?.time ?: 0L
            if (latest?.status == "invited" && until > System.currentTimeMillis()) {
                capture = Mode.REGISTER
            } else {
                notice = "Jendela pendaftaran wajah dari HR tidak lagi aktif. Hubungi HR untuk membuka kembali."
                refresh()
            }
        } catch (e: Exception) { notice = "Gagal memeriksa undangan: ${e.message}" }
        finally { busy = false }
    }

    fun startAttendance(mode: Mode, emp: Employee) = scope.launch {
        if (emp.deviceId.isNotBlank() && emp.deviceId != androidId()) { notice = "Akun ini terdaftar pada perangkat lain. Hubungi HR (${office.hrContact}) untuk memindahkan perangkat."; return@launch }
        busy = true
        try {
            val loc = Geo.currentLocation(ctx)
            guard = SecurityGuard.check(ctx)
            if (!guard.ok) return@launch
            if (loc == null) { notice = "Lokasi belum tersedia. Pastikan GPS aktif lalu coba lagi."; return@launch }
            val locationAgeMs = ((android.os.SystemClock.elapsedRealtimeNanos() - loc.elapsedRealtimeNanos) / 1_000_000L).coerceAtLeast(0L)
            if (locationAgeMs > 120_000L) { notice = "Data lokasi sudah terlalu lama. Ambil lokasi kembali lalu coba lagi."; return@launch }
            if (!loc.hasAccuracy() || !loc.accuracy.isFinite() || loc.accuracy <= 0f) { notice = "Akurasi GPS belum tersedia. Coba lagi di area terbuka."; return@launch }
            if (loc.hasAccuracy() && loc.accuracy > office.maxAccuracyM) {
                notice = "Akurasi GPS rendah (${loc.accuracy.roundToInt()} m). Pindah ke area terbuka lalu coba lagi."; return@launch
            }
            val dist = Geo.distanceM(loc.latitude, loc.longitude, office.lat, office.lng)
            if (mode == Mode.CHECK_IN && dist > office.radiusM) {
                notice = "Anda berada ${dist.roundToInt()} m dari kantor. Absen masuk hanya bisa dalam radius ${office.radiusM.roundToInt()} m."; return@launch
            }
            pendingLoc = PendingLocation(loc, dist)
            capture = mode
        } catch (e: Exception) { notice = "Gagal mengambil lokasi: ${e.message}" } finally { busy = false }
    }

    fun onCaptured(mode: Mode, r: CaptureResult) = scope.launch {
        capture = null
        busy = true
        val homeEmp = (screen as? Screen.Home)?.emp
        try {
            val u = Repo.user ?: return@launch
            if (mode == Mode.REGISTER) {
                val minPair = r.embeddings.flatMapIndexed { i, a -> r.embeddings.drop(i + 1).map { FaceEngine.cosine(a, it) } }.minOrNull() ?: 1f
                when {
                    r.startSimilarity < 0.5f || minPair < 0.7f -> floatingNotice = "Pengambilan gambar gagal, wajah kurang jelas."
                    else -> {
                        val current = Repo.employee(u.uid)
                        val gate = current?.faceEnrollmentUntil?.toDate()?.time ?: 0L
                        if (current?.status != "invited" || gate <= System.currentTimeMillis()) {
                            notice = "Masa pendaftaran wajah dari HR sudah berakhir atau belum dibuka. Periksa kembali status undangan."
                            refresh()
                        } else {
                            val masterJpeg = PhotoStorage.toJpeg(r.photo)
                            val masterBase64 = android.util.Base64.encodeToString(masterJpeg, android.util.Base64.NO_WRAP)
                            Repo.registerFace(u.uid, r.embeddings.flatMap { it.toList() }, masterBase64, r.spoofScore.toDouble())
                            refresh()
                            notice = "Pendaftaran wajah berhasil. Silakan kembali/temui HR untuk penetapan jabatan dan aktivasi akun."
                        }
                    }
                }
                return@launch
            }
            val s = screen as? Screen.Home ?: return@launch
            val emp = s.emp
            val type = if (mode == Mode.CHECK_IN) "checkIn" else "checkOut"
            val pending = pendingLoc ?: return@launch
            val loc = pending.location
            val locationAgeMs = ((android.os.SystemClock.elapsedRealtimeNanos() - loc.elapsedRealtimeNanos) / 1_000_000L).coerceAtLeast(0L)
            if (locationAgeMs > 120_000L) {
                pendingLoc = null
                notice = "Data lokasi sudah kedaluwarsa saat verifikasi wajah. Silakan ulangi absensi agar lokasi diperbarui."
                return@launch
            }
            if (r.embeddings.isEmpty() || emp.face.isEmpty() || emp.face.any { it.size != Employee.DIM }) {
                floatingNotice = "Data wajah belum lengkap atau rusak. Hubungi HR untuk memperbarui pendaftaran wajah."
                return@launch
            }
            val best = r.embeddings.maxOfOrNull { e ->
                if (e.size != Employee.DIM) -1f else emp.face.maxOfOrNull { FaceEngine.cosine(e, it) } ?: -1f
            } ?: -1f
            val fail: String? = when {
                r.spoofScore > office.spoofThreshold -> "Pengambilan gambar gagal, wajah kurang jelas."
                r.startSimilarity < 0.5f -> "Pengambilan gambar gagal, wajah kurang jelas."
                best < office.faceThreshold -> "Pengambilan gambar gagal, wajah kurang jelas."
                else -> null
            }
            if (fail != null) {
                floatingNotice = fail
                return@launch
            }
            val jpeg = PhotoStorage.toJpeg(r.photo)
            val ts = Repo.submitAttendance(
                type = type,
                emp = emp,
                lat = loc.latitude,
                lng = loc.longitude,
                accuracy = loc.accuracy.toDouble(),
                locationAgeMs = locationAgeMs,
                locationTimeMillis = loc.time,
                faceScore = best.toDouble(),
                spoofScore = r.spoofScore.toDouble(),
                startSimilarity = r.startSimilarity.toDouble(),
                deviceId = androidId(),
                photoJpeg = jpeg
            )
            pendingLoc = null
            Reminders.markDone(ctx, type)
            loadHome((screen as? Screen.Home)?.emp ?: emp)
            notice = if (mode == Mode.CHECK_IN) {
                val late = Repo.lateMinutes(ts, WorkSchedule.startTime(LocalDate.now(Config.ZONE), emp.workStart, emp.shiftLabel))
                when (Repo.lastLateLevel) {
                    "ringan" -> "Absen masuk tercatat pukul ${Repo.fmt(ts)}.\n\nPERINGATAN RINGAN: Anda absen setelah bel masuk. Mohon tiba dan absen sebelum bel berbunyi."
                    "berat" -> "Absen masuk tercatat pukul ${Repo.fmt(ts)}.\n\nPERINGATAN BERAT: Anda terlambat $late menit."
                    "berat_menunggu_hr" -> "Absen masuk tercatat pukul ${Repo.fmt(ts)}.\n\nAnda terlambat $late menit. Absen ini menunggu persetujuan HR. Ajukan Izin Terlambat."
                    "disetujui_hr" -> "Absen masuk tercatat pukul ${Repo.fmt(ts)}.\n\nIzin keterlambatan Anda telah disetujui HR."
                    else -> "Absen masuk tercatat pukul ${Repo.fmt(ts)}. Tepat waktu. Terima kasih!"
                }
            } else "Absen pulang tercatat pukul ${Repo.fmt(ts)}. Sampai jumpa!"
        } catch (e: Exception) {
            if (mode == Mode.REGISTER) {
                notice = "Pendaftaran wajah gagal: ${e.message ?: "silakan coba kembali."}"
            } else if (homeEmp != null) {
                val latest = try { Repo.todayServer(homeEmp.uid) } catch (_: Exception) { null }
                val savedAt = when (mode) {
                    Mode.CHECK_IN -> latest?.getTimestamp("checkIn.ts")
                    Mode.CHECK_OUT -> latest?.getTimestamp("checkOut.ts")
                    else -> null
                }
                if (latest != null) today = latest
                if (savedAt != null) {
                    notice = if (mode == Mode.CHECK_IN) {
                        "Absen masuk ternyata sudah tersimpan pukul ${Repo.fmt(savedAt)}. Riwayat telah diperbarui."
                    } else {
                        "Absen pulang ternyata sudah tersimpan pukul ${Repo.fmt(savedAt)}. Riwayat telah diperbarui."
                    }
                    try { history = Repo.history(homeEmp.uid, homeEmp) } catch (_: Exception) { }
                } else {
                    notice = when (e) {
                        is ApiError -> e.message ?: "Absensi ditolak oleh server."
                        else -> "Gagal mengirim absensi (${e.javaClass.simpleName}): ${e.message ?: "Tidak ada keterangan error."}. Riwayat server belum menunjukkan absensi tersimpan. Periksa koneksi sebelum mencoba lagi."
                    }
                }
            } else {
                notice = "Verifikasi gagal: ${e.message ?: "silakan coba kembali."}"
            }
        } finally {
            if (!r.photo.isRecycled) r.photo.recycle()
            busy = false
        }
    }

    val cap = capture
    if (cap != null) {
        FaceCaptureScreen(
            engine = engine,
            samples = if (cap == Mode.REGISTER) 3 else 1,
            challenges = remember(cap) {
                if (cap == Mode.REGISTER) listOf(LivenessAnalyzer.Challenge.NOD, listOf(LivenessAnalyzer.Challenge.BLINK, LivenessAnalyzer.Challenge.SMILE).random())
                else listOf(LivenessAnalyzer.Challenge.NOD)
            },
            title = if (cap == Mode.REGISTER) "Pendaftaran Wajah" else if (cap == Mode.CHECK_IN) "Absen Masuk" else "Absen Pulang",
            onResult = { onCaptured(cap, it) },
            onCancel = { capture = null }
        )
        return
    }

    Box(Modifier.fillMaxSize()) {
        when (val s = screen) {
            Screen.Loading -> Column(
                Modifier.fillMaxSize().background(Warm).padding(24.dp),
                verticalArrangement = Arrangement.Center,
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Image(painter = painterResource(id = R.drawable.portal_br_logo), contentDescription = "Logo PT Belgindo Raya", modifier = Modifier.size(112.dp), contentScale = androidx.compose.ui.layout.ContentScale.Fit)
                Spacer(Modifier.height(18.dp))
                Text("Aplikasi Portal", color = Navy, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                Text("PT. Belgindo Raya", color = Muted, style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(22.dp))
                CircularProgressIndicator(color = Teal)
            }
            Screen.Login -> LoginScreen(busy = busy, onLogin = { googleSignIn() })
            Screen.Register -> RegisterForm(draft, { draft = it }, ktpImage, ktpBusy, ktpWarnings, ktpRaw, { b -> onKtpPicked(b) },
                onSubmit = { submitRegistration() }, onLogout = { signOut() })
            is Screen.Pending -> {
                PendingScreen(
                    contact = office.hrContact,
                    busy = busy,
                    onRefresh = { scope.launch { busy = true; refresh(); busy = false } },
                    onLogout = { signOut() },
                    onCancel = { showCancelRegistration = true }
                )
                if (showCancelRegistration) {
                    AlertDialog(
                        onDismissRequest = { showCancelRegistration = false },
                        title = { Text("Batalkan pendaftaran?", color = Navy, fontWeight = FontWeight.Bold) },
                        text = {
                            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                Text(
                                    "Jika Anda sudah diterima di perusahaan lain atau tidak ingin melanjutkan, pendaftaran dan foto KTP akan dihapus dari antrean HR.",
                                    color = Ink,
                                    style = MaterialTheme.typography.bodySmall
                                )
                                OutlinedTextField(
                                    value = cancelReason,
                                    onValueChange = { cancelReason = it },
                                    label = { Text("Alasan (opsional)") },
                                    placeholder = { Text("Contoh: Diterima di perusahaan lain") },
                                    singleLine = true,
                                    modifier = Modifier.fillMaxWidth()
                                )
                            }
                        },
                        confirmButton = {
                            TextButton(onClick = { cancelRegistration() }, enabled = !busy) {
                                Text("Ya, batalkan", color = androidx.compose.ui.graphics.Color(0xFFB42318), fontWeight = FontWeight.Bold)
                            }
                        },
                        dismissButton = {
                            TextButton(onClick = { showCancelRegistration = false }, enabled = !busy) {
                                Text("Kembali")
                            }
                        }
                    )
                }
            }
            is Screen.Invited -> if (showFaceConsent) AgreementScreen(office.hrContact,
                onAccept = { confirmFaceConsent() }, onBack = { showFaceConsent = false })
            else InvitationScreen(s.emp, office.hrContact, busy,
                onEnroll = { showFaceConsent = true },
                onRespond = { response -> scope.launch {
                    busy = true
                    try { Repo.respondToInterview(response); refresh(); notice = if (response == "attending") "Konfirmasi hadir berhasil dikirim kepada HR." else "Konfirmasi tidak dapat hadir berhasil dikirim. HR dapat menjadwalkan ulang." }
                    catch (e: Exception) { notice = "Gagal mengirim konfirmasi: ${e.message}" }
                    finally { busy = false }
                } },
                onRefresh = { scope.launch { busy = true; refresh(); busy = false } }, onLogout = { signOut() })
            is Screen.FaceReady -> FaceReadyScreen(office.hrContact, busy,
                onRefresh = { scope.launch { busy = true; refresh(); busy = false } }, onLogout = { signOut() })
            is Screen.Rejected -> RejectedScreen(s.rejection, busy,
                onRefresh = { scope.launch { busy = true; refresh(); busy = false } }, onLogout = { signOut() })
            is Screen.Home -> HomeScreen(s.emp, office, today, history, permissionHistory, overtimeHistory, overtimeToday,
                onIn = { startAttendance(Mode.CHECK_IN, s.emp) }, onOut = { startAttendance(Mode.CHECK_OUT, s.emp) },
                onStartOvertime = { reason, endTime -> scope.launch {
                    busy = true
                    try { val otStatus = Repo.startOvertime(s.emp, reason, endTime); loadHome(s.emp); notice = if (otStatus == "hr_pending") "Pengajuan lembur tercatat. Tidak ada Mandor untuk kelompok Anda; HR akan memeriksa kemudian." else "Pengajuan lembur dikirim ke Mandor kelompok Anda." }
                    catch (e: Exception) { notice = "Gagal mengajukan lembur: ${e.message}" }
                    finally { busy = false }
                } },
                onRequest = { category, startDate, endDate, reason, requestedTime, photo -> scope.launch {
                    busy = true
                    var uploadedAttachmentFileId: String? = null
                    try {
                        if (category == "Datang Terlambat") {
                            val latePhoto = photo?.let {
                                val path = "late_permissions/${LocalDate.now(Config.ZONE).toString().take(7)}/${s.emp.uid}_${System.currentTimeMillis()}.jpg"
                                val fileId = PhotoStorage.uploadDocument(path, it, "image/jpeg"); uploadedAttachmentFileId = fileId; fileId
                            }
                            Repo.submitLatePermission(s.emp.uid, s.emp, startDate, reason, requestedTime ?: "", latePhoto)
                            notice = "Pengajuan datang terlambat berhasil dikirim dan menunggu pemeriksaan HRD."
                        } else {
                            val photoPath = photo?.let {
                                val path = "absences/${LocalDate.now(Config.ZONE).toString().take(7)}/${s.emp.uid}_${System.currentTimeMillis()}.jpg"
                                val fileId = PhotoStorage.uploadDocument(path, it, "image/jpeg"); uploadedAttachmentFileId = fileId; fileId
                            }
                            Repo.submitAbsence(s.emp.uid, s.emp, startDate, endDate, reason, category, photoPath)
                            notice = "Pengajuan $category berhasil dikirim dan menunggu pemeriksaan HRD."
                        }
                        loadHome(s.emp)
                    } catch (e: Exception) {
                        uploadedAttachmentFileId?.let { fileId -> runCatching { Repo.cleanupUnreferencedPhoto(fileId) } }
                        notice = "Pengajuan gagal dikirim: ${e.message}"
                    } finally { busy = false }
                } },
                onCorrection = { date, type, time, reason ->
                    Repo.requestAttendanceCorrection(date, type, time, reason)
                    loadHome(s.emp)
                },
                onLogout = { signOut() })
        }
        if (busy) Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
        SnackbarHost(
            hostState = floatingSnackbar,
            modifier = Modifier
                .align(Alignment.Center)
                .fillMaxWidth()
                .widthIn(max = 440.dp)
                .padding(horizontal = 24.dp)
        )
    }
    notice?.let { AlertDialog(onDismissRequest = { notice = null }, confirmButton = { TextButton({ notice = null }) { Text("OK") } }, text = { Text(it) }) }
}

internal fun normBirth(s: String): String? {
    val t = s.trim().replace('/', '-').replace('.', '-')
    val a = Regex("""(\d{4})-(\d{1,2})-(\d{1,2})""").matchEntire(t)
    val b = Regex("""(\d{1,2})-(\d{1,2})-(\d{4})""").matchEntire(t)
    val (y, m, d) = when {
        a != null -> a.destructured.let { Triple(it.component1(), it.component2(), it.component3()) }
        b != null -> b.destructured.let { Triple(it.component3(), it.component2(), it.component1()) }
        else -> return null
    }
    return try { java.time.LocalDate.of(y.toInt(), m.toInt(), d.toInt()).toString() } catch (e: Exception) { null }
}

internal fun ageFromBirth(value: String, today: LocalDate = LocalDate.now(Config.ZONE)): Int? {
    val iso = normBirth(value) ?: return null
    return runCatching {
        val born = LocalDate.parse(iso)
        if (born.isAfter(today)) null else java.time.Period.between(born, today).years
    }.getOrNull()
}

internal val Navy = androidx.compose.ui.graphics.Color(0xFF102A43)
internal val Ink = androidx.compose.ui.graphics.Color(0xFF243B53)
internal val Muted = androidx.compose.ui.graphics.Color(0xFF627D98)
internal val Teal = androidx.compose.ui.graphics.Color(0xFF168C83)
internal val TealPale = androidx.compose.ui.graphics.Color(0xFFE7F5F2)
internal val Warm = androidx.compose.ui.graphics.Color(0xFFF7F5F0)
internal val Line = androidx.compose.ui.graphics.Color(0xFFE3E8EE)
internal val AmberPale = androidx.compose.ui.graphics.Color(0xFFFFF4D6)

@Composable
internal fun BrandHeader(subtitle: String = "ABSENSI KARYAWAN") {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(11.dp)) {
        Surface(color = Navy, shape = androidx.compose.foundation.shape.RoundedCornerShape(13.dp), modifier = Modifier.size(42.dp)) {
            Box(contentAlignment = Alignment.Center) { Text("◷", color = androidx.compose.ui.graphics.Color.White, style = MaterialTheme.typography.headlineMedium) }
        }
        Column {
            Text("Aplikasi Portal", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.ExtraBold)
            Text(subtitle, color = Muted, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold, letterSpacing = androidx.compose.ui.unit.TextUnit.Unspecified)
        }
    }
}

@Composable
internal fun PageShell(content: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxSize().background(Warm).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 22.dp), verticalArrangement = Arrangement.spacedBy(16.dp), content = content)
}

@Composable
private fun LoginScreen(busy: Boolean, onLogin: () -> Unit) {
    PageShell {
        BrandHeader()
        Spacer(Modifier.height(18.dp))
        Text("Selamat datang kembali.", color = Navy, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        Text("Mulai hari kerja dengan tenang. Kelola kehadiran dan informasi karyawan dalam satu tempat.", color = Muted, style = MaterialTheme.typography.bodyLarge)
        Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), shape = androidx.compose.foundation.shape.RoundedCornerShape(20.dp), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) {
            Column(Modifier.fillMaxWidth().padding(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                Text("Masuk ke akun", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("Gunakan akun Google perusahaan atau akun Google yang akan didaftarkan.", color = Muted)
                Button(onClick = onLogin, enabled = !busy, modifier = Modifier.fillMaxWidth().height(54.dp), colors = ButtonDefaults.buttonColors(containerColor = Teal), shape = androidx.compose.foundation.shape.RoundedCornerShape(13.dp)) {
                    Text(if (busy) "Menghubungkan..." else "Masuk dengan Google", fontWeight = FontWeight.Bold)
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Surface(color = TealPale, shape = androidx.compose.foundation.shape.RoundedCornerShape(8.dp)) { Text("✓", Modifier.padding(horizontal = 9.dp, vertical = 5.dp), color = Teal, fontWeight = FontWeight.Bold) }
                    Text("Data pendaftaran dan kehadiran tersinkron dengan sistem perusahaan.", color = Muted, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
        Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), shape = androidx.compose.foundation.shape.RoundedCornerShape(18.dp)) {
            Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(7.dp)) {
                Text("AREA KERJA TERVERIFIKASI", color = Teal, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                Text("Lokasi dan identitas diperiksa sebelum absensi", color = Navy, fontWeight = FontWeight.SemiBold)
                Text("Pastikan kamera dan GPS perangkat aktif ketika melakukan pendaftaran maupun absensi.", color = Muted, style = MaterialTheme.typography.bodySmall)
            }
        }
        Text("Portal BR · Absensi Karyawan", color = Muted, style = MaterialTheme.typography.labelSmall, modifier = Modifier.align(Alignment.CenterHorizontally))
    }
}

@Composable
private fun PendingScreen(
    contact: String,
    busy: Boolean,
    onRefresh: () -> Unit,
    onLogout: () -> Unit,
    onCancel: () -> Unit
) {
    CandidateStatusPage("MENUNGGU", "Pendaftaran diterima", "Data diri dan foto KTP sudah dikirim untuk diperiksa HR. Pada tahap ini belum diambil foto wajah atau data biometrik.", contact, busy, onRefresh, onLogout) {
        Text("HR akan menghubungi Anda jika mengundang interview. Periksa status kembali nanti; aplikasi juga memperbarui status otomatis saat tetap terbuka.", color = Muted)
        OutlinedButton(
            onClick = onCancel,
            enabled = !busy,
            modifier = Modifier.fillMaxWidth(),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = androidx.compose.ui.graphics.Color(0xFFB42318)),
            border = androidx.compose.foundation.BorderStroke(1.dp, androidx.compose.ui.graphics.Color(0xFFB42318)),
            shape = androidx.compose.foundation.shape.RoundedCornerShape(12.dp)
        ) {
            Text("Batalkan pendaftaran", fontWeight = FontWeight.SemiBold)
        }
    }
}

@Composable
private fun InvitationScreen(emp: Employee, contact: String, busy: Boolean, onEnroll: () -> Unit, onRespond: (String) -> Unit, onRefresh: () -> Unit, onLogout: () -> Unit) {
    val until = emp.faceEnrollmentUntil?.toDate()?.time ?: 0L
    val gateOpen = until > System.currentTimeMillis()
    CandidateStatusPage("UNDANGAN INTERVIEW", "Anda diundang", "${invitationLabel(emp)}\n\nPersiapkan diri dan hadir sesuai jadwal yang diberikan HR.", contact, busy, onRefresh, onLogout) {
        HorizontalDivider(color = Line)
        when (emp.interviewResponse) {
            "attending" -> Text("Konfirmasi: Anda menyatakan akan hadir.", color = Teal, fontWeight = FontWeight.SemiBold)
            "cannot_attend" -> Text("Konfirmasi: Anda tidak dapat hadir. Menunggu jadwal ulang dari HR.", color = Muted, fontWeight = FontWeight.SemiBold)
            else -> {
                Text("Mohon konfirmasi kehadiran Anda agar HR dapat membuka pendaftaran wajah saat jadwal interview.", color = Muted)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { onRespond("attending") }, enabled = !busy, modifier = Modifier.weight(1f)) { Text("Saya akan hadir") }
                    OutlinedButton(onClick = { onRespond("cannot_attend") }, enabled = !busy, modifier = Modifier.weight(1f)) { Text("Tidak dapat hadir") }
                }
            }
        }
        Text(if (gateOpen) "Pendaftaran wajah dibuka HR hingga ${formatLocalDateTime(emp.faceEnrollmentUntil)}." else "Pendaftaran wajah belum dibuka HR atau jendela dua jamnya sudah berakhir.", color = Muted)
        if (gateOpen && emp.interviewResponse == "attending") Button(onEnroll, modifier = Modifier.fillMaxWidth().heightIn(min = 50.dp), colors = ButtonDefaults.buttonColors(containerColor = Teal), shape = androidx.compose.foundation.shape.RoundedCornerShape(12.dp)) { Text("Lanjut ke persetujuan dan pendaftaran wajah", fontWeight = FontWeight.Bold) }
        else Text("Jika jendela pendaftaran telah berakhir, hubungi HR untuk membukanya kembali.", color = Ink, style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun FaceReadyScreen(contact: String, busy: Boolean, onRefresh: () -> Unit, onLogout: () -> Unit) {
    CandidateStatusPage("WAJAH TEREGISTRASI", "Silakan kembali ke HR", "Pendaftaran wajah berhasil diterima. Akun Anda belum aktif dan belum dapat digunakan untuk absensi.", contact, busy, onRefresh, onLogout) {
        Text("HR akan meninjau data, menetapkan jabatan, dan mengaktifkan akun. Silakan kembali/temui HR untuk melanjutkan tahap tersebut.", color = Muted)
    }
}

@Composable
private fun RejectedScreen(rejection: RegistrationRejection, busy: Boolean, onRefresh: () -> Unit, onLogout: () -> Unit) {
    val expiry = rejection.expiresAt?.toDate()?.let { formatDate(it.time) } ?: "belum tersedia"
    CandidateStatusPage("PENDAFTARAN DITOLAK", "Status pendaftaran: ditolak", "HR telah menolak pendaftaran ini. Silakan hubungi HR jika memerlukan informasi lebih lanjut.", "", busy, onRefresh, onLogout) {
        Text("Pendaftaran ulang tersedia setelah: $expiry", color = Muted)
        Text("Data identitas/KTP pendaftaran sebelumnya telah dihapus oleh HR.", color = Muted, style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun CandidateStatusPage(
    label: String, title: String, message: String, contact: String, busy: Boolean,
    onRefresh: () -> Unit, onLogout: () -> Unit, extra: @Composable ColumnScope.() -> Unit
) {
    PageShell {
        BrandHeader()
        Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), shape = androidx.compose.foundation.shape.RoundedCornerShape(20.dp), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) {
            Column(Modifier.fillMaxWidth().padding(20.dp), verticalArrangement = Arrangement.spacedBy(13.dp)) {
                Surface(color = AmberPale, shape = androidx.compose.foundation.shape.RoundedCornerShape(10.dp)) { Text(label, Modifier.padding(horizontal = 12.dp, vertical = 7.dp), color = androidx.compose.ui.graphics.Color(0xFF9A6700), style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold) }
                Text(title, color = Navy, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                Text(message, color = Muted)
                extra()
                if (contact.isNotBlank()) Text("Kontak HR: $contact", color = Ink, fontWeight = FontWeight.Medium)
                Button(onClick = onRefresh, enabled = !busy, modifier = Modifier.fillMaxWidth().height(50.dp), colors = ButtonDefaults.buttonColors(containerColor = Teal), shape = androidx.compose.foundation.shape.RoundedCornerShape(12.dp)) { Text(if (busy) "Memeriksa..." else "Periksa status pendaftaran") }
                OutlinedButton(onClick = onLogout, modifier = Modifier.fillMaxWidth(), shape = androidx.compose.foundation.shape.RoundedCornerShape(12.dp)) { Text("Keluar", color = Navy) }
            }
        }
    }
}

private fun invitationLabel(emp: Employee): String {
    val time = emp.interviewAt?.let { formatLocalDateTime(it) } ?: "jadwal belum ditentukan"
    val note = emp.interviewNote.trim().ifBlank { "lokasi/catatan akan diinformasikan HR" }
    return "Diundang interview: $time, $note"
}

private fun formatLocalDateTime(timestamp: Timestamp?): String =
    timestamp?.let { formatTimestamp(it.toDate().time) } ?: "belum ditentukan"

private fun formatTimestamp(epochMillis: Long): String = try {
    val fmt = DateTimeFormatter.ofPattern("EEEE, dd MMM, HH.mm", Locale("id", "ID"))
    NameFmt.title(java.time.Instant.ofEpochMilli(epochMillis).atZone(Config.ZONE).format(fmt))
} catch (_: Exception) { "jadwal belum tersedia" }

private fun formatDate(epochMillis: Long): String = try {
    val fmt = DateTimeFormatter.ofPattern("dd MMMM yyyy", Locale("id", "ID"))
    NameFmt.title(java.time.Instant.ofEpochMilli(epochMillis).atZone(Config.ZONE).format(fmt))
} catch (_: Exception) { "tanggal belum tersedia" }

@Composable
private fun Centered(title: String, body: String, content: @Composable ColumnScope.() -> Unit = {}) {
    Column(Modifier.fillMaxSize().background(Warm).padding(24.dp).verticalScroll(rememberScrollState()), Arrangement.Center, Alignment.CenterHorizontally) {
        BrandHeader()
        Spacer(Modifier.height(28.dp))
        Text(title, color = Navy, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        if (body.isNotEmpty()) { Spacer(Modifier.height(12.dp)); Text(body, color = Muted) }
        Spacer(Modifier.height(20.dp)); content()
    }
}

@Composable
private fun HomeScreen(
    emp: Employee, officeConfig: OfficeConfig, today: DocumentSnapshot?, history: List<DayRecord>,
    permissions: List<PermissionRecord>, overtimes: List<OvertimeRecord>, overtimeToday: DocumentSnapshot?,
    onIn: () -> Unit, onOut: () -> Unit, onStartOvertime: (String, String) -> Unit,
    onRequest: (String, String, String, String, String?, ByteArray?) -> Unit,
    onCorrection: suspend (String, String, String, String) -> Unit,
    onLogout: () -> Unit
) {
    val ctx = LocalContext.current
    val correctionScope = rememberCoroutineScope()
    var showAttendanceCorrection by remember { mutableStateOf(false) }
    var correctionDate by remember { mutableStateOf(LocalDate.now(Config.ZONE).toString()) }
    var correctionType by remember { mutableStateOf("masuk") }
    var correctionTime by remember { mutableStateOf("") }
    var correctionReason by remember { mutableStateOf("") }
    var correctionBusy by remember { mutableStateOf(false) }
    var correctionMessage by remember { mutableStateOf<String?>(null) }
    var selectedTab by remember { mutableIntStateOf(0) }
    var privateMasterPhotoUrl by remember(emp.masterPhoto) { mutableStateOf<String?>(null) }
    LaunchedEffect(emp.uid, emp.masterPhoto) {
        privateMasterPhotoUrl = if (emp.masterPhoto.isNotBlank()) runCatching { Repo.myMasterPhotoUrl() }.getOrNull() else null
    }
    var rIn by remember { mutableStateOf(Reminders.remindIn(ctx)) }
    var rOut by remember { mutableStateOf(Reminders.remindOut(ctx)) }
    var showAbsence by remember { mutableStateOf(false) }
    var showOvertime by remember { mutableStateOf(false) }
    var showCalendar by remember { mutableStateOf(false) }
    var overtimeReason by remember { mutableStateOf("") }
    val scheduleDate = LocalDate.now(Config.ZONE)
    val effectiveWorkEnd = WorkSchedule.endTime(scheduleDate, emp.workEnd, emp.shiftLabel)
    val effectiveWorkStart = WorkSchedule.startTime(scheduleDate, emp.workStart, emp.shiftLabel)
    var overtimeEndTime by remember(emp.workEnd, emp.shiftLabel, scheduleDate) { mutableStateOf(WorkSchedule.overtimeDefaultEnd(scheduleDate, emp.workEnd, emp.shiftLabel)) }
    var calendarMonth by remember { mutableStateOf(LocalDate.now(Config.ZONE).withDayOfMonth(1)) }
    var selectedCalendarDate by remember { mutableStateOf(LocalDate.now(Config.ZONE)) }
    val calendarYear = calendarMonth.year
    var holidayRows by remember { mutableStateOf<List>>(emptyList()) }
    var calendarLoading by remember { mutableStateOf(false) }
    var calendarError by remember { mutableStateOf<String?>(null) }
    var mandorRows by remember { mutableStateOf<List>>(emptyList()) }
    var mandorLoading by remember { mutableStateOf(false) }
    var mandorActionId by remember { mutableStateOf<String?>(null) }
    var mandorMessage by remember { mutableStateOf<String?>(null) }
    val mandorScope = rememberCoroutineScope()
    LaunchedEffect(emp.uid, emp.isCoordinator) {
        if (emp.isCoordinator) {
            while (true) {
                mandorLoading = mandorRows.isEmpty()
                try { mandorRows = Repo.mandorOvertimes(); mandorMessage = null }
                catch (e: Exception) { mandorMessage = e.message ?: "Gagal memuat pengajuan lembur tim." }
                finally { mandorLoading = false }
                delay(15_000)
            }
        } else { mandorRows = emptyList() }
    }
    fun decideMandorOvertime(id: String, decision: String) {
        mandorScope.launch {
            mandorActionId = id
            try {
                Repo.reviewMandorOvertime(id, decision)
                mandorRows = Repo.mandorOvertimes()
                mandorMessage = if (decision == "approved") "Pengajuan lembur berhasil disetujui." else "Pengajuan lembur ditolak."
            } catch (e: Exception) { mandorMessage = e.message ?: "Keputusan gagal disimpan." }
            finally { mandorActionId = null }
        }
    }
    var notices by remember { mutableStateOf<List>>(emptyList()) }
    var correctionHistory by remember { mutableStateOf<List>>(emptyList()) }
    var warningLetters by remember { mutableStateOf<List>>(emptyList()) }
    var noticeStatus by remember { mutableStateOf<String?>(null) }
    var selectedNotice by remember { mutableStateOf?>(null) }
    fun noticeId(n: Map<String, Any?>): String = (n["id"] ?: n["\u0024id"] ?: "${n["waktu"]}|${n["judul"]}").toString()
    val unreadNoticeCount = notices.count { it["read"] != true }
    var gpsBusy by remember { mutableStateOf(false) }
    var gpsDragX by remember { mutableFloatStateOf(0f) }
    var gpsDragY by remember { mutableFloatStateOf(0f) }
    var gpsFabSize by remember { mutableStateOf(IntSize.Zero) }
    val screenConfig = LocalConfiguration.current
    val density = LocalDensity.current
    val screenWidthPx = with(density) { screenConfig.screenWidthDp.dp.roundToPx() }
    val screenHeightPx = with(density) { screenConfig.screenHeightDp.dp.roundToPx() }
    val gpsDragEdgePx = with(density) { 16.dp.roundToPx() }
    val gpsScope = rememberCoroutineScope()
    LaunchedEffect(selectedTab) {
        if (selectedTab == 0 || selectedTab == 3) {
            noticeStatus = "Memuat…"
            noticeStatus = try {
                notices = Repo.notifications()
                warningLetters = Repo.warningLetters()
                if (notices.isEmpty() && warningLetters.isEmpty()) "Belum ada pemberitahuan atau surat peringatan." else null
            } catch (e: Exception) { "Pemberitahuan gagal dimuat: ${e.message}" }
        }
        if (selectedTab == 1) {
            correctionHistory = runCatching { Repo.attendanceCorrections() }.getOrDefault(emptyList())
        }
    }
    fun refreshGps() {
        if (gpsBusy) return
        gpsBusy = true
        gpsScope.launch {
            val pesan = try {
                val loc = Geo.currentLocation(ctx)
                if (loc == null) "Lokasi belum didapat. Pastikan GPS aktif." else {
                    val jarak = Geo.distanceM(loc.latitude, loc.longitude, officeConfig.lat, officeConfig.lng)
                    "GPS diperbarui: ${jarak.toInt()} m dari kantor, akurasi ±${loc.accuracy.toInt()} m"
                }
            } catch (e: Exception) { "Gagal memperbarui GPS: ${e.message}" }
            android.widget.Toast.makeText(ctx, pesan, android.widget.Toast.LENGTH_LONG).show()
            gpsBusy = false
        }
    }
    LaunchedEffect(selectedTab, calendarYear) {
        if (selectedTab == 0) {
            calendarLoading = true
            calendarError = null
            try { holidayRows = Repo.holidays(calendarYear) }
            catch (e: Exception) { calendarError = "Kalender belum dapat dimuat. Periksa koneksi lalu coba lagi." }
            finally { calendarLoading = false }
        }
    }
    val inTs = today?.getTimestamp("checkIn.ts")
    val outTs = today?.getTimestamp("checkOut.ts")
    var currentTime by remember { mutableStateOf(LocalTime.now(Config.ZONE)) }
    var liveOvertime by remember(overtimeToday?.id) { mutableStateOf(overtimeToday) }
    LaunchedEffect(emp.uid) {
        while (true) {
            currentTime = LocalTime.now(Config.ZONE)
            liveOvertime = try { Repo.activeOvertime(emp.uid) } catch (_: Exception) { liveOvertime }
            delay(15_000)
        }
    }
    val afterWorkEnd = WorkSchedule.isWorkDay(scheduleDate, emp.workDays) && runCatching { !currentTime.isBefore(LocalTime.parse(effectiveWorkEnd)) }.getOrDefault(false)
    val otStatusForLock = liveOvertime?.getString("status") ?: "none"
    val otEndTime = liveOvertime?.getString("endTime")
    val clockOutLocked = otStatusForLock in listOf("approved", "hr_pending") && runCatching {
        val end = LocalTime.parse(otEndTime ?: LocalTime.parse(effectiveWorkEnd).plusHours(4).format(DateTimeFormatter.ofPattern("HH:mm")))
        currentTime.isBefore(end.minusMinutes(5))
    }.getOrDefault(true)
    val drawerState = rememberDrawerState(DrawerValue.Closed)
    val drawerScope = rememberCoroutineScope()
    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            ModalDrawerSheet {
                Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 18.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                    BrandHeader("MENU KARYAWAN")
                    Text(emp.name, color = Navy, fontWeight = FontWeight.Bold)
                    Text(emp.position, color = Muted, style = MaterialTheme.typography.bodySmall)
                }
                HorizontalDivider(color = Line)
                val menuItems = buildList {
                    add(Triple(0, "⌂", "Beranda")); add(Triple(3, "✉", "Notifikasi")); add(Triple(1, "▤", "Riwayat Absensi"))
                    if (emp.isCoordinator) add(Triple(7, "✓", "Persetujuan Lembur Tim"))
                    add(Triple(4, "●", "Profil Saya")); add(Triple(6, "⚙", "Pengaturan"))
                }
                menuItems.forEach { (tab, symbol, label) ->
                    NavigationDrawerItem(
                        icon = { Text(symbol, style = MaterialTheme.typography.titleLarge, color = Teal) },
                        label = { Text(label, fontWeight = if (selectedTab == tab) FontWeight.Bold else FontWeight.Medium) },
                        selected = selectedTab == tab,
                        onClick = { selectedTab = tab; drawerScope.launch { drawerState.close() } },
                        modifier = Modifier.padding(NavigationDrawerItemDefaults.ItemPadding)
                    )
                }
                Spacer(Modifier.weight(1f))
                NavigationDrawerItem(icon = { Text("⇥", color = androidx.compose.ui.graphics.Color(0xFFB42318)) }, label = { Text("Keluar") }, selected = false,
                    onClick = { drawerScope.launch { drawerState.close() }; onLogout() }, modifier = Modifier.padding(NavigationDrawerItemDefaults.ItemPadding))
                Spacer(Modifier.height(12.dp))
            }
        }
    ) {
    Scaffold(
        containerColor = Warm,
        floatingActionButton = {
            if (selectedTab == 0) {
                FloatingActionButton(
                    onClick = { refreshGps() },
                    modifier = Modifier
                        .onSizeChanged { gpsFabSize = it }
                        .offset {
                            val minX = -(screenWidthPx - gpsFabSize.width - gpsDragEdgePx).coerceAtLeast(0).toFloat()
                            val minY = -(screenHeightPx - gpsFabSize.height - gpsDragEdgePx).coerceAtLeast(0).toFloat()
                            val max = gpsDragEdgePx.toFloat()
                            IntOffset(gpsDragX.coerceIn(minX, max).roundToInt(), gpsDragY.coerceIn(minY, max).roundToInt())
                        }
                        .pointerInput(screenWidthPx, screenHeightPx, gpsFabSize, gpsDragEdgePx) {
                            detectDragGestures { change, dragAmount ->
                                change.consume()
                                val minX = -(screenWidthPx - gpsFabSize.width - gpsDragEdgePx).coerceAtLeast(0).toFloat()
                                val minY = -(screenHeightPx - gpsFabSize.height - gpsDragEdgePx).coerceAtLeast(0).toFloat()
                                val max = gpsDragEdgePx.toFloat()
                                gpsDragX = (gpsDragX + dragAmount.x).coerceIn(minX, max)
                                gpsDragY = (gpsDragY + dragAmount.y).coerceIn(minY, max)
                            }
                        },
                    containerColor = Teal,
                    contentColor = androidx.compose.ui.graphics.Color.White
                ) {
                    Text(if (gpsBusy) "…" else "↻", style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold)
                }
            }
        },
        bottomBar = {
            NavigationBar(containerColor = androidx.compose.ui.graphics.Color.White) {
                NavigationBarItem(selected = selectedTab == 0, onClick = { selectedTab = 0 },
                    icon = { Text("⌂", style = MaterialTheme.typography.titleLarge) }, label = { Text("Beranda") })
                NavigationBarItem(selected = selectedTab == 3, onClick = { selectedTab = 3 },
                    icon = {
                        Box {
                            Text("✉", style = MaterialTheme.typography.titleLarge)
                            if (unreadNoticeCount > 0) Box(Modifier.align(Alignment.TopEnd).offset(x = 10.dp, y = (-7).dp)
                                .defaultMinSize(minWidth = 17.dp, minHeight = 17.dp)
                                .background(androidx.compose.ui.graphics.Color(0xFFD92D20), androidx.compose.foundation.shape.CircleShape)
                                .padding(horizontal = 4.dp), contentAlignment = Alignment.Center) {
                                Text(if (unreadNoticeCount > 99) "99+" else unreadNoticeCount.toString(), color = androidx.compose.ui.graphics.Color.White, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                            }
                        }
                    }, label = { Text("Notifikasi") })
                NavigationBarItem(selected = false, enabled = outTs == null && !clockOutLocked,
                    onClick = { if (inTs == null) onIn() else onOut() },
                    icon = {
                        Box(Modifier.offset(y = (-5).dp).size(50.dp)
                            .background(Teal, androidx.compose.foundation.shape.CircleShape),
                            contentAlignment = Alignment.Center) {
                            Text("◎", color = androidx.compose.ui.graphics.Color.White,
                                style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
                        }
                    },
                    label = { Text("ABSEN", fontWeight = FontWeight.Bold) })
                NavigationBarItem(selected = selectedTab == 1, onClick = { selectedTab = 1 },
                    icon = { Text("▤", style = MaterialTheme.typography.titleLarge) }, label = { Text("Riwayat") })
                NavigationBarItem(selected = selectedTab == 4, onClick = { selectedTab = 4 },
                    icon = { Text("●", style = MaterialTheme.typography.titleLarge) }, label = { Text("Profil") })
            }
        }
    ) { inset ->
        Column(Modifier.fillMaxSize().background(Warm).verticalScroll(rememberScrollState())
            .padding(start = 20.dp, end = 20.dp, top = 18.dp, bottom = inset.calculateBottomPadding() + if (selectedTab == 0) 90.dp else 18.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)) {
            when (selectedTab) {
                0 -> {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            Surface(
                                onClick = { drawerScope.launch { drawerState.open() } },
                                color = androidx.compose.ui.graphics.Color.Transparent,
                                shape = androidx.compose.foundation.shape.RoundedCornerShape(12.dp),
                                modifier = Modifier.size(42.dp)
                            ) {
                                Image(
                                    painter = painterResource(id = R.drawable.portal_br_logo),
                                    contentDescription = "Logo Portal BR",
                                    contentScale = androidx.compose.ui.layout.ContentScale.Fit,
                                    modifier = Modifier.fillMaxSize()
                                )
                            }
                            Text("Portal BR", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.ExtraBold)
                        }
                        TextButton(onClick = { showCalendar = true }) { Text("▦  KALENDER", color = Teal, fontWeight = FontWeight.Bold) }
                    }
                    Text(
                        scheduleDate.format(DateTimeFormatter.ofPattern("EEEE, dd MMMM yyyy", Locale("id", "ID"))).replaceFirstChar { it.titlecase(Locale("id", "ID")) },
                        color = Navy,
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Spacer(Modifier.height(8.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                        Text("Selamat Datang,", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text("${emp.name} · ${emp.position}", color = Navy, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    }
                    Text("Absen Hari Ini", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), shape = androidx.compose.foundation.shape.RoundedCornerShape(18.dp), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) {
                        Column(Modifier.fillMaxWidth().padding(13.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                AttendanceTime("MASUK", inTs?.let { Repo.fmt(it) } ?: "—", Modifier.weight(1f))
                                AttendanceTime("PULANG", outTs?.let { Repo.fmt(it) } ?: "—", Modifier.weight(1f))
                            }
                            if (inTs != null) {
                                val l = Repo.lateMinutes(inTs, WorkSchedule.startTime(scheduleDate, emp.workStart, emp.shiftLabel))
                                if (l > 0) Text("Terlambat $l menit", color = androidx.compose.ui.graphics.Color(0xFFB42318), fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                    OutlinedButton(onClick = { showAbsence = true }, modifier = Modifier.fillMaxWidth(), colors = ButtonDefaults.outlinedButtonColors(contentColor = Teal), border = androidx.compose.foundation.BorderStroke(1.dp, Teal)) { Text("PENGAJUAN IZIN", fontWeight = FontWeight.Bold) }
                    OutlinedButton(onClick = { showAttendanceCorrection = true }, modifier = Modifier.fillMaxWidth(), colors = ButtonDefaults.outlinedButtonColors(contentColor = Teal), border = androidx.compose.foundation.BorderStroke(1.dp, Teal)) { Text("KOREKSI ABSENSI", fontWeight = FontWeight.Bold) }
                    if (showAttendanceCorrection) {
                        AlertDialog(onDismissRequest = { showAttendanceCorrection = false },
                            title = { Text("Pengajuan Koreksi Absensi", color = Navy, fontWeight = FontWeight.Bold) },
                            text = { Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedTextField(value = correctionDate, onValueChange = { correctionDate = it }, label = { Text("Tanggal (YYYY-MM-DD)") }, singleLine = true)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    FilterChip(selected = correctionType == "masuk", onClick = { correctionType = "masuk" }, label = { Text("Absen masuk") })
                                    FilterChip(selected = correctionType == "pulang", onClick = { correctionType = "pulang" }, label = { Text("Absen pulang") })
                                }
                                OutlinedTextField(value = correctionTime, onValueChange = { correctionTime = it }, label = { Text("Jam yang benar (HH:mm)") }, singleLine = true)
                                OutlinedTextField(value = correctionReason, onValueChange = { correctionReason = it }, label = { Text("Alasan koreksi") }, minLines = 2)
                                Text("Waktu asli tetap disimpan. Perubahan hanya berlaku setelah disetujui HR.", color = Muted, style = MaterialTheme.typography.bodySmall)
                                correctionMessage?.let { Text(it, color = androidx.compose.ui.graphics.Color(0xFFB42318)) }
                            } },
                            confirmButton = { TextButton(onClick = {
                                correctionScope.launch {
                                    correctionBusy = true
                                    correctionMessage = null
                                    try {
                                        onCorrection(correctionDate.trim(), correctionType, correctionTime.trim(), correctionReason.trim())
                                        showAttendanceCorrection = false
                                        correctionMessage = "Pengajuan koreksi berhasil dikirim dan menunggu persetujuan HR."
                                        correctionTime = ""
                                        correctionReason = ""
                                    } catch (e: Exception) {
                                        correctionMessage = "Pengajuan koreksi gagal: ${e.message}"
                                    } finally { correctionBusy = false }
                                }
                            }, enabled = !correctionBusy && correctionDate.matches(Regex("\\d{4}-\\d{2}-\\d{2}")) && correctionTime.matches(Regex("([01]\\d|2[0-3]):[0-5]\\d")) && correctionReason.isNotBlank()) { Text(if (correctionBusy) "Mengirim…" else "Kirim") } },
                            dismissButton = { TextButton(onClick = { showAttendanceCorrection = false }) { Text("Batal") } })
                    } else {
                        correctionMessage?.let { Text(it, color = Teal) }
                    }
                    if (inTs != null && outTs == null) {
                        Text("Anda belum absen pulang", color = androidx.compose.ui.graphics.Color(0xFF9A6700), fontWeight = FontWeight.Bold,
                            modifier = Modifier.fillMaxWidth().background(androidx.compose.ui.graphics.Color(0xFFFFF7E8), androidx.compose.foundation.shape.RoundedCornerShape(10.dp)).padding(12.dp))
                    }
                    if (outTs == null) {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            Button(onClick = { if (inTs == null) onIn() else onOut() }, enabled = !(inTs != null && clockOutLocked), modifier = Modifier.weight(1f), colors = ButtonDefaults.buttonColors(containerColor = Teal)) {
                                Text(if (inTs == null) "ABSEN MASUK" else "ABSEN PULANG")
                            }
                            if (afterWorkEnd) Button(onClick = { showOvertime = true }, modifier = Modifier.weight(1f), colors = ButtonDefaults.buttonColors(containerColor = androidx.compose.ui.graphics.Color(0xFFB45309))) { Text("AJUKAN LEMBUR") }
                        }
                    }
                    if (notices.isNotEmpty()) {
                        Column(Modifier.fillMaxWidth().background(androidx.compose.ui.graphics.Color.White, androidx.compose.foundation.shape.RoundedCornerShape(14.dp))
                            .border(1.dp, Line, androidx.compose.foundation.shape.RoundedCornerShape(14.dp)).padding(13.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("PEMBARUAN TERBARU", color = Navy, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.labelLarge)
                            notices.take(4).forEach { n ->
                                Column(Modifier.fillMaxWidth().background(Warm, androidx.compose.foundation.shape.RoundedCornerShape(9.dp)).padding(10.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                                    Text(n["judul"]?.toString().orEmpty().ifBlank { "Pemberitahuan" }, color = Navy, fontWeight = FontWeight.SemiBold)
                                    Text(n["waktu"]?.toString().orEmpty(), color = Muted, style = MaterialTheme.typography.labelSmall)
                                    Text(n["isi"]?.toString().orEmpty(), color = Ink, style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }
                    if (emp.isCoordinator) {
                        Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White),
                            shape = androidx.compose.foundation.shape.RoundedCornerShape(18.dp),
                            border = androidx.compose.foundation.BorderStroke(1.dp, Teal)) {
                            Column(Modifier.fillMaxWidth().padding(17.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Column {
                                        Text("PERSETUJUAN LEMBUR TIM", color = Teal, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                                        Text("Tugas Mandor / Koordinator", color = Navy, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                    }
                                    Text("${mandorRows.size}", color = androidx.compose.ui.graphics.Color.White, modifier = Modifier
                                        .background(Teal, androidx.compose.foundation.shape.CircleShape).padding(horizontal = 11.dp, vertical = 5.dp), fontWeight = FontWeight.Bold)
                                }
                                Text("Pengajuan lembur anggota tim Anda. Persetujuan dilakukan dari aplikasi ini.", color = Muted, style = MaterialTheme.typography.bodySmall)
                                if (mandorLoading) LinearProgressIndicator(Modifier.fillMaxWidth(), color = Teal)
                                mandorMessage?.let { Text(it, color = if (it.contains("gagal", true) || it.contains("error", true)) androidx.compose.ui.graphics.Color(0xFFB42318) else Muted, style = MaterialTheme.typography.bodySmall) }
                                if (!mandorLoading && mandorRows.isEmpty()) Text("Tidak ada pengajuan lembur yang menunggu persetujuan.", color = Muted, style = MaterialTheme.typography.bodySmall)
                                mandorRows.forEach { row ->
                                    val requestId = row["_id"]?.toString().orEmpty()
                                    Column(Modifier.fillMaxWidth().background(Warm, androidx.compose.foundation.shape.RoundedCornerShape(12.dp)).padding(12.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                        Text(row["name"]?.toString().orEmpty().ifBlank { "Karyawan" }, color = Navy, fontWeight = FontWeight.Bold)
                                        Text("${row["position"] ?: "—"} · ${row["workArea"] ?: "—"}", color = Muted, style = MaterialTheme.typography.bodySmall)
                                        Text("Tanggal: ${row["date"] ?: "—"} · Target selesai: ${row["endTime"] ?: "—"} WIB", color = Ink, style = MaterialTheme.typography.bodySmall)
                                        Text("Pekerjaan: ${row["reason"] ?: "—"}", color = Ink)
                                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                            OutlinedButton(onClick = { decideMandorOvertime(requestId, "rejected") }, enabled = requestId.isNotBlank() && mandorActionId == null, modifier = Modifier.weight(1f)) { Text(if (mandorActionId == requestId) "Memproses…" else "Tolak") }
                                            Button(onClick = { decideMandorOvertime(requestId, "approved") }, enabled = requestId.isNotBlank() && mandorActionId == null, modifier = Modifier.weight(1f), colors = ButtonDefaults.buttonColors(containerColor = Teal)) { Text(if (mandorActionId == requestId) "Memproses…" else "Setujui") }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    run {
                        val otStatus = liveOvertime?.getString("status") ?: "none"
                        if (otStatus in listOf("pending", "approved", "active", "completed", "hr_pending", "completed_pending_hr", "hr_confirmed", "completed_hr_confirmed", "rejected")) {
                            Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color(0xFFFFF7E8)), shape = androidx.compose.foundation.shape.RoundedCornerShape(18.dp), border = androidx.compose.foundation.BorderStroke(1.dp, androidx.compose.ui.graphics.Color(0xFFE9C46A))) {
                                Column(Modifier.fillMaxWidth().padding(17.dp), verticalArrangement = Arrangement.spacedBy(9.dp)) {
                                    Text("LEMBUR", color = androidx.compose.ui.graphics.Color(0xFF8A5A00), style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                                    when {
                                        otStatus == "pending" -> {
                                            Text("Menunggu persetujuan Mandor kelompok Anda", color = Navy, fontWeight = FontWeight.SemiBold)
                                            Text("Pekerjaan: ${liveOvertime?.getString("reason") ?: "—"} · Rencana selesai ${liveOvertime?.getString("endTime") ?: "—"} WIB", color = Muted, style = MaterialTheme.typography.bodySmall)
                                        }
                                        otStatus == "hr_pending" || otStatus == "hr_confirmed" -> {
                                            Text(if (otStatus == "hr_confirmed") "Lembur telah diperiksa HR" else "Lembur tercatat · menunggu pemeriksaan HR", color = Navy, fontWeight = FontWeight.SemiBold)
                                            Text("Tidak ada Mandor yang ditugaskan. Anda dapat absen pulang 5 menit sebelum ${liveOvertime?.getString("endTime") ?: "—"} WIB.", color = Muted, style = MaterialTheme.typography.bodySmall)
                                            if (clockOutLocked) Text("Absen pulang lembur belum aktif.", color = androidx.compose.ui.graphics.Color(0xFFB45309), fontWeight = FontWeight.SemiBold)
                                            else Button(onClick = onOut, modifier = Modifier.fillMaxWidth(), colors = ButtonDefaults.buttonColors(containerColor = Teal)) { Text("ABSEN PULANG") }
                                        }
                                        otStatus == "completed_pending_hr" -> Text("Lembur selesai · menunggu pemeriksaan HR", color = Navy, fontWeight = FontWeight.SemiBold)
                                        otStatus == "hr_confirmed" || otStatus == "completed_hr_confirmed" -> Text("Lembur telah diperiksa HR", color = Navy, fontWeight = FontWeight.SemiBold)
                                        otStatus == "approved" || otStatus == "active" -> {
                                            Text("Lembur disetujui Mandor", color = Navy, fontWeight = FontWeight.SemiBold)
                                            Text("Rencana selesai ${otEndTime ?: "—"} WIB. Tombol absen pulang aktif 5 menit sebelum waktu tersebut.", color = Muted, style = MaterialTheme.typography.bodySmall)
                                            if (clockOutLocked) Text("Absen pulang sementara terkunci.", color = androidx.compose.ui.graphics.Color(0xFFB45309), fontWeight = FontWeight.SemiBold)
                                            else Button(onClick = onOut, modifier = Modifier.fillMaxWidth(), colors = ButtonDefaults.buttonColors(containerColor = Teal)) { Text("ABSEN PULANG") }
                                        }
                                        otStatus == "rejected" -> Text("Pengajuan lembur ditolak Mandor. Silakan hubungi Mandor/HR.", color = androidx.compose.ui.graphics.Color(0xFFB42318), fontWeight = FontWeight.SemiBold)
                                        otStatus == "completed" -> Text("Lembur selesai · tercatat untuk HRD", color = Navy, fontWeight = FontWeight.SemiBold)
                                        else -> Unit
                                    }
                                }
                            }
                        }
                    }
                }
                1 -> {
                    BrandHeader("RIWAYAT KEHADIRAN")
                    Text("Riwayat absensi", color = Navy, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                    if (history.isEmpty()) Text("Belum ada riwayat kehadiran.", color = Muted)
                    history.forEach { day -> Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) {
                        Row(Modifier.fillMaxWidth().padding(14.dp), horizontalArrangement = Arrangement.SpaceBetween) { Column { Text(day.date, color = Navy, fontWeight = FontWeight.SemiBold); if (day.lateMinutes > 0) Text("Terlambat ${day.lateMinutes} menit", color = androidx.compose.ui.graphics.Color(0xFF9E3A38)) }; Text("${day.inTime ?: "—"} → ${day.outTime ?: "—"}", color = Ink) }
                    } }
                    Text("Riwayat lembur", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    if (overtimes.isEmpty()) Text("Belum ada riwayat lembur.", color = Muted)
                    overtimes.forEach { o -> Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) { Column(Modifier.fillMaxWidth().padding(13.dp)) { Text("${o.date} · ${o.status.uppercase()}", color = Navy, fontWeight = FontWeight.Bold); Text("${o.startTime ?: "—"} → ${o.endTime ?: "berlangsung"} WIB", color = Ink); Text(o.reason, color = Muted) } } }
                    Text("Riwayat koreksi absensi", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    if (correctionHistory.isEmpty()) Text("Belum ada pengajuan koreksi absensi.", color = Muted)
                    correctionHistory.forEach { c ->
                        Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) {
                            Column(Modifier.fillMaxWidth().padding(13.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("${c["date"] ?: "—"} · ${if (c["type"] == "masuk") "Absen masuk" else "Absen pulang"}", color = Navy, fontWeight = FontWeight.Bold)
                                Text("Asli: ${c["originalTime"] ?: "—"} · Diajukan: ${c["requestedTime"] ?: "—"}", color = Ink)
                                Text("Status: ${c["status"] ?: "pending"}", color = if (c["status"] == "approved") Teal else Muted, fontWeight = FontWeight.SemiBold)
                                if (c["correctedTime"]?.toString()?.isNotBlank() == true) Text("Waktu efektif: ${c["correctedTime"]}", color = Teal)
                                Text(c["reason"]?.toString().orEmpty(), color = Muted, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                    Text("Riwayat pengajuan izin", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    if (permissions.isEmpty()) Text("Belum ada riwayat pengajuan izin.", color = Muted)
                    permissions.forEach { a -> Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) { Column(Modifier.fillMaxWidth().padding(13.dp)) {
                        Text("${a.category} · ${a.date}${if (a.endDate != a.date) " – ${a.endDate}" else ""}", color = Navy, fontWeight = FontWeight.Bold)
                        Text(if (a.status == "pending") "MENUNGGU PERSETUJUAN HR" else a.status.uppercase(), color = if (a.status == "approved") Teal else if (a.status == "rejected") androidx.compose.ui.graphics.Color(0xFFB42318) else androidx.compose.ui.graphics.Color(0xFFB7791F), fontWeight = FontWeight.SemiBold)
                        if (!a.requestedTime.isNullOrBlank()) Text("Waktu diminta: ${a.requestedTime} WIB", color = Muted)
                        Text(a.reason, color = Ink)
                    } } }
                }
                3 -> {
                    BrandHeader("NOTIFIKASI")
                    Text("Pemberitahuan perusahaan", color = Navy, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                    noticeStatus?.let { Text(it, color = Muted) }
                    notices.forEach { n ->
                        val nid = noticeId(n)
                        val isUnread = n["read"] != true
                        Card(Modifier.fillMaxWidth().clickable { selectedNotice = n; if (isUnread && nid.isNotBlank()) { notices = notices.map { if (noticeId(it) == nid) it + ("read" to true) else it }; gpsScope.launch { runCatching { Repo.markNotificationRead(nid) }.onFailure { noticeStatus = "Gagal menyimpan status baca ke server: ${it.message}" } } } }, colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), border = androidx.compose.foundation.BorderStroke(1.dp, if (isUnread) Teal else Line)) {
                            Row(Modifier.fillMaxWidth().padding(14.dp), verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                if (isUnread) Box(Modifier.padding(top = 5.dp).size(9.dp).background(Teal, androidx.compose.foundation.shape.CircleShape))
                                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    Text(n["judul"].toString().ifBlank { "Pemberitahuan" }, color = Navy, fontWeight = if (isUnread) FontWeight.Bold else FontWeight.Medium)
                                    Text(n["isi"].toString().replace('\n', ' ').take(115).let { if (n["isi"].toString().length > 115) "$it…" else it }, color = Ink, maxLines = 2, style = MaterialTheme.typography.bodyMedium)
                                    Text(n["waktu"].toString().take(16).replace("T", " · "), color = Muted, style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }
                    Text("Surat peringatan", color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    if (warningLetters.isEmpty()) Text("Tidak ada surat peringatan.", color = Muted)
                    warningLetters.forEach { sp ->
                        val revoked = sp["status"].toString() == "retracted"
                        Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), border = androidx.compose.foundation.BorderStroke(1.dp, if (revoked) Line else androidx.compose.ui.graphics.Color(0xFFB7791F))) {
                            Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                Text("${sp["jenis"] ?: "SP"} · ${sp["nomorSurat"] ?: "—"}", color = Navy, fontWeight = FontWeight.Bold)
                                Text("Tanggal terbit: ${sp["tanggalTerbit"] ?: "—"}", color = Muted, style = MaterialTheme.typography.bodySmall)
                                Text(if (revoked) "STATUS: DICABUT" else "STATUS: DITERBITKAN", color = if (revoked) Muted else androidx.compose.ui.graphics.Color(0xFF9A6700), fontWeight = FontWeight.SemiBold)
                                Text(sp["alasan"].toString(), color = Ink)
                                sp["keterangan"].toString().takeIf { it.isNotBlank() }?.let { Text(it, color = Muted) }
                                if (revoked) Text("Alasan pencabutan: ${sp["retractionReason"] ?: "—"}", color = Muted, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }
                6 -> {
                    BrandHeader("PENGATURAN APLIKASI")
                    Text("Pengaturan", color = Navy, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                    Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), shape = androidx.compose.foundation.shape.RoundedCornerShape(18.dp), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) {
                        Column(Modifier.fillMaxWidth().padding(17.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("PENGINGAT ABSENSI", color = Teal, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                            Text("Atur pengingat pribadi untuk membantu Anda tidak lupa melakukan absensi.", color = Muted, style = MaterialTheme.typography.bodySmall)
                            Row(verticalAlignment = Alignment.CenterVertically) { Checkbox(rIn, { rIn = it; Reminders.setRemindIn(ctx, it) }); Text("Ingatkan pukul ${WorkSchedule.startTime(scheduleDate, emp.workStart, emp.shiftLabel)} jika belum absen masuk", color = Ink, style = MaterialTheme.typography.bodySmall) }
                            Row(verticalAlignment = Alignment.CenterVertically) { Checkbox(rOut, { rOut = it; Reminders.setRemindOut(ctx, it) }); Text("Ingatkan jam pulang: mengikuti jadwal ${emp.shiftLabel.uppercase()}; Minggu tanpa notifikasi", color = Ink, style = MaterialTheme.typography.bodySmall) }
                        }
                    }
                    Text(
                        "Versi Android ${BuildConfig.VERSION_NAME} · Build ${BuildConfig.VERSION_CODE}",
                        color = Muted,
                        style = MaterialTheme.typography.labelSmall,
                        modifier = Modifier.fillMaxWidth().padding(top = 2.dp),
                        textAlign = androidx.compose.ui.text.style.TextAlign.Center
                    )
                }
                7 -> {
                    BrandHeader("TUGAS MANDOR")
                    Text("Persetujuan lembur tim", color = Navy, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                    Text("Hanya pengajuan anggota tim yang menjadi tanggung jawab Anda.", color = Muted)
                    if (mandorLoading) LinearProgressIndicator(Modifier.fillMaxWidth(), color = Teal)
                    mandorMessage?.let { Text(it, color = Muted) }
                    if (!mandorLoading && mandorRows.isEmpty()) Text("Tidak ada pengajuan lembur yang menunggu persetujuan.", color = Muted)
                    mandorRows.forEach { row ->
                        val requestId = row["_id"]?.toString().orEmpty()
                        Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), border = androidx.compose.foundation.BorderStroke(1.dp, Line)) {
                            Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text(row["name"]?.toString().orEmpty().ifBlank { "Karyawan" }, color = Navy, fontWeight = FontWeight.Bold)
                                Text("${row["position"] ?: "—"} · ${row["workArea"] ?: "—"}", color = Muted, style = MaterialTheme.typography.bodySmall)
                                Text("${row["date"] ?: "—"} · Selesai ${row["endTime"] ?: "—"} WIB", color = Ink)
                                Text("Pekerjaan: ${row["reason"] ?: "—"}", color = Ink)
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    OutlinedButton(onClick = { decideMandorOvertime(requestId, "rejected") }, enabled = requestId.isNotBlank() && mandorActionId == null, modifier = Modifier.weight(1f)) { Text("Tolak") }
                                    Button(onClick = { decideMandorOvertime(requestId, "approved") }, enabled = requestId.isNotBlank() && mandorActionId == null, modifier = Modifier.weight(1f), colors = ButtonDefaults.buttonColors(containerColor = Teal)) { Text("Setujui") }
                                }
                            }
                        }
                    }
                }
                else -> {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) { BrandHeader("PROFIL KARYAWAN"); TextButton(onClick = onLogout) { Text("Keluar") } }
                    Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White), border = androidx.compose.foundation.BorderStroke(1.dp, Line), shape = androidx.compose.foundation.shape.RoundedCornerShape(20.dp)) {
                        Column(Modifier.fillMaxWidth().padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(9.dp)) {
                            if (!privateMasterPhotoUrl.isNullOrBlank()) {
                                AsyncImage(model = privateMasterPhotoUrl, contentDescription = "Foto profil ${emp.name}", modifier = Modifier.size(112.dp).clip(androidx.compose.foundation.shape.CircleShape), contentScale = ContentScale.Crop)
                            } else Surface(modifier = Modifier.size(112.dp), color = Teal, shape = androidx.compose.foundation.shape.CircleShape) { Box(contentAlignment = Alignment.Center) { Text(emp.name.take(1).uppercase(), color = androidx.compose.ui.graphics.Color.White, style = MaterialTheme.typography.headlineLarge) } }
                            Text(emp.name, color = Navy, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                            Text(emp.position, color = Muted)
                            if (emp.employeeId.isNotBlank()) {
                                Text(emp.employeeId, color = Teal, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.ExtraBold)
                                val qr = remember(emp.employeeId) { makeQrBitmap(emp.employeeId) }
                                qr?.let { Image(bitmap = it.asImageBitmap(), contentDescription = "QR Code ID karyawan", modifier = Modifier.size(190.dp)) }
                                Text("Tunjukkan QR ini saat diperlukan untuk identifikasi karyawan.", color = Muted, style = MaterialTheme.typography.bodySmall)
                            } else {
                                Text("ID karyawan belum diterbitkan HR.", color = Muted)
                            }
                            HorizontalDivider()
                            ProfileField("Email", emp.email); ProfileField("Telepon", emp.phone); ProfileField("Tanggal lahir", emp.birthDate); ProfileField("Umur", ageFromBirth(emp.birthDate)?.let { "$it tahun" } ?: "—"); ProfileField("Jadwal kerja hari ini", "${effectiveWorkStart} – ${effectiveWorkEnd} WIB")
                        }
                    }
                }
            }
        }
    }
    }
    if (showCalendar) AlertDialog(
        onDismissRequest = { showCalendar = false },
        title = { Text("Kalender Kehadiran", color = Navy, fontWeight = FontWeight.Bold) },
        text = {
            Box(Modifier.fillMaxWidth().heightIn(max = 520.dp).verticalScroll(rememberScrollState())) {
                EmployeeMonthlyCalendar(
                    emp = emp, month = calendarMonth, selectedDate = selectedCalendarDate,
                    rows = holidayRows, loading = calendarLoading, error = calendarError,
                    onPreviousMonth = { val m = calendarMonth.minusMonths(1); calendarMonth = m; selectedCalendarDate = m },
                    onNextMonth = { val m = calendarMonth.plusMonths(1); calendarMonth = m; selectedCalendarDate = m },
                    onSelectDate = { selectedCalendarDate = it }
                )
            }
        },
        confirmButton = { TextButton(onClick = { showCalendar = false }) { Text("Tutup") } }
    )
    if (showOvertime) AlertDialog(onDismissRequest = { showOvertime = false }, title = { Text("Pengajuan Lembur") },
        text = { Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedTextField(value = overtimeReason, onValueChange = { overtimeReason = it }, label = { Text("Pekerjaan") }, minLines = 3)
            OutlinedTextField(value = overtimeEndTime, onValueChange = { v -> if (v.length <= 5 && v.all { it.isDigit() || it == ':' }) overtimeEndTime = v }, label = { Text("Jam Selesai Lembur (HH:mm)") }, singleLine = true)
            Text("Default: 4 jam setelah jadwal pulang (${runCatching { LocalTime.parse(effectiveWorkEnd).plusHours(4).format(DateTimeFormatter.ofPattern("HH:mm")) }.getOrDefault("20:00")} WIB).", color = Muted, style = MaterialTheme.typography.bodySmall)
        } },
        confirmButton = { TextButton(onClick = { val r = overtimeReason.trim(); val t = overtimeEndTime.trim(); if (r.isNotEmpty() && runCatching { LocalTime.parse(t); true }.getOrDefault(false)) { showOvertime = false; overtimeReason = ""; onStartOvertime(r, t) } }) { Text("Kirim Pengajuan") } },
        dismissButton = { TextButton(onClick = { showOvertime = false }) { Text("Batal") } })
    if (showAbsence) UnifiedRequestDialog(emp, onDismiss = { showAbsence = false }, onSubmit = { category, startDate, endDate, reason, time, photo -> showAbsence = false; onRequest(category, startDate, endDate, reason, time, photo) })
    selectedNotice?.let { n ->
        AlertDialog(onDismissRequest = { selectedNotice = null },
            title = { Text(n["judul"].toString().ifBlank { "Pemberitahuan" }, color = Navy, fontWeight = FontWeight.Bold) },
            text = { Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(n["waktu"].toString().take(16).replace("T", " · "), color = Muted, style = MaterialTheme.typography.bodySmall)
                Text(n["isi"].toString(), color = Ink)
            } },
            confirmButton = { TextButton(onClick = { selectedNotice = null }) { Text("Tutup") } })
    }
}

@Composable private fun ProfileField(label: String, value: String) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) { Text(label, color = Muted); Text(value.ifBlank { "—" }, color = Ink, fontWeight = FontWeight.Medium) }
}

private fun makeQrBitmap(value: String): Bitmap? = try {
    val matrix = QRCodeWriter().encode(value, BarcodeFormat.QR_CODE, 480, 480)
    Bitmap.createBitmap(480, 480, Bitmap.Config.ARGB_8888).also { bmp ->
        for (x in 0 until 480) for (y in 0 until 480) bmp.setPixel(x, y, if (matrix[x, y]) android.graphics.Color.BLACK else android.graphics.Color.WHITE)
    }
} catch (_: Exception) { null }

@Composable
private fun EmployeeMonthlyCalendar(
    emp: Employee,
    month: LocalDate,
    selectedDate: LocalDate,
    rows: List>,
    loading: Boolean,
    error: String?,
    onPreviousMonth: () -> Unit,
    onNextMonth: () -> Unit,
    onSelectDate: (LocalDate) -> Unit
) {
    val holidays = remember(rows) { rows.associateBy { it["date"]?.toString().orEmpty() } }
    val today = LocalDate.now(Config.ZONE)
    val monthName = month.format(DateTimeFormatter.ofPattern("MMMM yyyy", Locale("id", "ID")))
    val weekdays = listOf("Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min")
    val firstDay = month.withDayOfMonth(1)
    val leading = firstDay.dayOfWeek.value - 1
    val totalCells = ((leading + month.lengthOfMonth() + 6) / 7) * 7
    val dates = (0 until totalCells).map { index ->
        val day = index - leading + 1
        if (day in 1..month.lengthOfMonth()) month.withDayOfMonth(day) else null
    }
    val selectedHoliday = holidays[selectedDate.toString()]
    val selectedWorkday = selectedDate.dayOfWeek != java.time.DayOfWeek.SUNDAY && (emp.workDays.isEmpty() || selectedDate.dayOfWeek.value in emp.workDays)
    val selectedLabel = when {
        selectedHoliday != null -> (if (selectedHoliday["type"] == "national") "Libur nasional" else "Cuti bersama") + " · " + (selectedHoliday["name"] ?: "")
        selectedDate.dayOfWeek == java.time.DayOfWeek.SUNDAY -> "Minggu · hari libur, tidak ada pengingat absensi"
        emp.workDays.isEmpty() -> "Hari kerja · ${WorkSchedule.startTime(selectedDate, emp.workStart, emp.shiftLabel)}–${WorkSchedule.endTime(selectedDate, emp.workEnd, emp.shiftLabel)} WIB"
        selectedWorkday -> "Hari kerja · ${WorkSchedule.startTime(selectedDate, emp.workStart, emp.shiftLabel)}–${WorkSchedule.endTime(selectedDate, emp.workEnd, emp.shiftLabel)} WIB"
        else -> "Hari non-kerja sesuai jadwal karyawan"
    }
    Card(
        colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color.White),
        shape = androidx.compose.foundation.shape.RoundedCornerShape(18.dp),
        border = androidx.compose.foundation.BorderStroke(1.dp, Line)
    ) {
        Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                Column {
                    Text("KALENDER KEHADIRAN", color = Teal, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                    Text(monthName.replaceFirstChar { if (it.isLowerCase()) it.titlecase(Locale("id", "ID")) else it.toString() }, color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = onPreviousMonth, contentPadding = PaddingValues(horizontal = 8.dp)) { Text("‹", color = Navy, style = MaterialTheme.typography.headlineSmall) }
                    TextButton(onClick = onNextMonth, contentPadding = PaddingValues(horizontal = 8.dp)) { Text("›", color = Navy, style = MaterialTheme.typography.headlineSmall) }
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                weekdays.forEachIndexed { index, day ->
                    Text(day, modifier = Modifier.weight(1f), color = if (index == 6) androidx.compose.ui.graphics.Color(0xFFB42318) else Muted,
                        style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
                }
            }
            dates.chunked(7).forEach { week ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                    week.forEachIndexed { column, date ->
                        val holiday = date?.let { holidays[it.toString()] }
                        val isSelected = date == selectedDate
                        val isToday = date == today
                        val isOff = date != null && (date.dayOfWeek == java.time.DayOfWeek.SUNDAY || (emp.workDays.isNotEmpty() && date.dayOfWeek.value !in emp.workDays))
                        val bg = when {
                            isSelected -> Teal.copy(alpha = 0.15f)
                            isToday -> androidx.compose.ui.graphics.Color(0xFFEAF2FF)
                            else -> androidx.compose.ui.graphics.Color.Transparent
                        }
                        Column(
                            Modifier.weight(1f).height(48.dp)
                                .background(bg, androidx.compose.foundation.shape.RoundedCornerShape(9.dp))
                                .then(if (date != null) Modifier.clickable { onSelectDate(date) } else Modifier)
                                .padding(vertical = 4.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.Center
                        ) {
                            if (date != null) {
                                Text(date.dayOfMonth.toString(), color = when {
                                    holiday != null -> androidx.compose.ui.graphics.Color(0xFFB42318)
                                    column == 5 -> Navy
                                    column == 6 -> androidx.compose.ui.graphics.Color(0xFFB42318)
                                    isOff -> Muted
                                    else -> Navy
                                }, fontWeight = if (isSelected || isToday || holiday != null) FontWeight.Bold else FontWeight.Medium,
                                    style = MaterialTheme.typography.bodyMedium)
                                Box(Modifier.size(5.dp).background(
                                    when {
                                        holiday != null -> androidx.compose.ui.graphics.Color(0xFFB42318)
                                        isToday -> Teal
                                        else -> androidx.compose.ui.graphics.Color.Transparent
                                    }, androidx.compose.foundation.shape.CircleShape))
                            }
                        }
                    }
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("● Libur", color = androidx.compose.ui.graphics.Color(0xFFB42318), style = MaterialTheme.typography.labelSmall)
                Text("● Hari ini", color = Teal, style = MaterialTheme.typography.labelSmall)
                Text("Abu-abu: non-kerja", color = Muted, style = MaterialTheme.typography.labelSmall)
            }
            if (loading) LinearProgressIndicator(Modifier.fillMaxWidth(), color = Teal)
            error?.let { Text(it, color = androidx.compose.ui.graphics.Color(0xFFB42318), style = MaterialTheme.typography.bodySmall) }
            HorizontalDivider(color = Line)
            Text(selectedDate.format(DateTimeFormatter.ofPattern("EEEE, dd MMMM yyyy", Locale("id", "ID"))).replaceFirstChar { it.titlecase(Locale("id", "ID")) }, color = Navy, fontWeight = FontWeight.Bold)
            Text(selectedLabel, color = if (selectedHoliday != null) androidx.compose.ui.graphics.Color(0xFFB42318) else Muted, style = MaterialTheme.typography.bodySmall)
            if (emp.workDays.isEmpty()) Text("Jadwal hari kerja belum lengkap pada profil. Kalender tetap mengenali hari berdasarkan tanggal.", color = Muted, style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun UnifiedRequestDialog(
    emp: Employee, onDismiss: () -> Unit,
    onSubmit: (String, String, String, String, String?, ByteArray?) -> Unit
) {
    val ctx = LocalContext.current
    val categories = listOf("Datang Terlambat", "Izin Pulang Lebih Cepat", "Tidak Masuk", "Cuti")
    var category by remember { mutableStateOf(categories[0]) }
    var expanded by remember { mutableStateOf(false) }
    var reason by remember { mutableStateOf("") }
    var startDate by remember { mutableStateOf(LocalDate.now(Config.ZONE).toString()) }
    var endDate by remember { mutableStateOf(LocalDate.now(Config.ZONE).toString()) }
    var requestedTime by remember { mutableStateOf("") }
    var photo by remember { mutableStateOf<ByteArray?>(null) }
    var photoLabel by remember { mutableStateOf("Belum ada foto (opsional)") }
    var camUri by remember { mutableStateOf<android.net.Uri?>(null) }
    val maxBytes = 2 * 1024 * 1024

    fun chooseDate(initial: String, update: (String) -> Unit) {
        val d = try { LocalDate.parse(initial) } catch (_: Exception) { LocalDate.now(Config.ZONE) }
        DatePickerDialog(ctx, { _, y, m, day -> update(LocalDate.of(y, m + 1, day).toString()) }, d.year, d.monthValue - 1, d.dayOfMonth).show()
    }
    fun accept(bmp: Bitmap?) {
        if (bmp == null) { photoLabel = "Gambar tidak dapat dibaca"; return }
        val bytes = ImageUtil.compressJpeg(bmp, maxBytes)
        photo = bytes
        photoLabel = "Foto terpilih (%.1f MB dari maks. 2 MB)".format(bytes.size / 1048576.0)
    }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) accept(ImageUtil.decodeUri(ctx, uri, 2000))
    }
    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        if (ok) accept(camUri?.let { ImageUtil.decodeUri(ctx, it, 2000) })
    }
    fun takePhoto() {
        val f = java.io.File(ctx.cacheDir, "pendukung_${System.currentTimeMillis()}.jpg")
        val u = androidx.core.content.FileProvider.getUriForFile(ctx, "${ctx.packageName}.fileprovider", f)
        camUri = u
        camera.launch(u)
    }

    val isLate = category == "Datang Terlambat"
    val isEarlyOut = category == "Izin Pulang Lebih Cepat"
    val validTime = runCatching { LocalTime.parse(requestedTime) }.isSuccess
    AlertDialog(
        onDismissRequest = onDismiss, title = { Text("Pengajuan Izin") },
        modifier = Modifier.fillMaxWidth(0.96f),
        properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false),
        text = { Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(value = emp.name, onValueChange = {}, readOnly = true, label = { Text("Nama karyawan") }, modifier = Modifier.fillMaxWidth())
            Box {
                OutlinedButton(onClick = { expanded = true }, modifier = Modifier.fillMaxWidth()) { Text("Jenis pengajuan: $category") }
                DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                    categories.forEach { item ->
                        DropdownMenuItem(text = { Text(item) }, onClick = {
                            category = item; expanded = false
                            if (item == "Cuti") reason = "Ambil cuti" else if (reason == "Ambil cuti") reason = ""
                        })
                    }
                }
            }
            OutlinedTextField(
                value = startDate, onValueChange = {}, readOnly = true, label = { Text(if (isLate) "Tanggal kedatangan" else "Tanggal mulai") },
                modifier = Modifier.fillMaxWidth(), trailingIcon = { TextButton({ chooseDate(startDate) { startDate = it; if (endDate < it) endDate = it } }) { Text("Kalender") } }
            )
            if (!isLate && !isEarlyOut) OutlinedTextField(
                value = endDate, onValueChange = {}, readOnly = true, label = { Text("Tanggal sampai") },
                modifier = Modifier.fillMaxWidth(), trailingIcon = { TextButton({ chooseDate(endDate) { endDate = it } }) { Text("Kalender") } }
            )
            if (isLate) MaskedField(
                value = requestedTime, onValueChange = { requestedTime = it }, mask = "##:##",
                label = "Jam kedatangan", placeholder = "HH:mm", modifier = Modifier.fillMaxWidth(),
                isError = requestedTime.length == 5 && !validTime
            )
            OutlinedTextField(value = reason, onValueChange = { reason = it }, label = { Text(when (category) { "Cuti" -> "Alasan cuti"; "Izin Pulang Lebih Cepat" -> "Alasan pulang lebih cepat"; else -> "Alasan" }) }, minLines = 2, modifier = Modifier.fillMaxWidth())
            Text("Foto pendukung dokumen (opsional, maks. 2 MB)", color = Ink, style = MaterialTheme.typography.labelLarge)
            Text(photoLabel, color = Muted, style = MaterialTheme.typography.bodySmall)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton({ picker.launch("image/*") }) { Text("Galeri") }
                OutlinedButton({ takePhoto() }) { Text("Kamera") }
                if (photo != null) TextButton({ photo = null; photoLabel = "Belum ada foto (opsional)" }) { Text("Hapus foto") }
            }
        } },
        confirmButton = {
            TextButton(
                enabled = reason.isNotBlank() && startDate <= endDate && (!isLate || validTime),
                onClick = { onSubmit(category, startDate, if (isEarlyOut) startDate else endDate, reason.trim(), if (isLate) requestedTime else null, photo) }
            ) { Text("Kirim") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Batal") } }
    )
}

@Composable
private fun AttendanceTime(label: String, value: String, modifier: Modifier = Modifier) {
    Surface(modifier, color = androidx.compose.ui.graphics.Color(0xFFF0F5F4), shape = androidx.compose.foundation.shape.RoundedCornerShape(12.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Text(label, color = Teal, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
            Text(value, color = Navy, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        }
    }
}