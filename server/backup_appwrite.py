#!/usr/bin/env python3
"""Encrypted export of Appwrite TablesDB + Storage. Run from APK/server."""
from __future__ import annotations
import getpass, hashlib, json, os, sys, time
from datetime import datetime, timezone
from pathlib import Path
import requests
import pyzipper

BASE = os.getenv("APPWRITE_ENDPOINT", "https://sgp.cloud.appwrite.io/v1").rstrip("/")
PROJECT = os.getenv("APPWRITE_PROJECT_ID", "6b28d1ee00115d5b8027")
DB = os.getenv("APPWRITE_DATABASE", "belgindo")
BUCKET = os.getenv("APPWRITE_BUCKET", "berkas")
HERE = Path(__file__).resolve().parent


def read_key():
    path = Path(os.getenv("APPWRITE_API_KEY_FILE", HERE / "apikey.txt"))
    if not path.is_file():
        raise RuntimeError(f"File API key tidak ditemukan: {path}")
    key = path.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise RuntimeError("File API key kosong.")
    return key


def query(method, values):
    return json.dumps({"method": method, "values": values}, separators=(",", ":"))


class Appwrite:
    def __init__(self):
        self.headers = {"X-Appwrite-Project": PROJECT, "X-Appwrite-Key": read_key()}

    def request(self, method, path, **kwargs):
        response = requests.request(method, BASE + path, headers=self.headers, timeout=90, **kwargs)
        if response.status_code >= 400:
            try: message = response.json().get("message", response.text)
            except Exception: message = response.text
            raise RuntimeError(f"Appwrite {method} {path}: HTTP {response.status_code}: {str(message)[:300]}")
        return response

    def iter_pages(self, path, key):
        offset = 0
        while True:
            response = self.request("GET", path, params={"queries[]": [query("limit", [100]), query("offset", [offset])]})
            page = response.json().get(key) or []
            for item in page: yield item
            if len(page) < 100: return
            offset += len(page)

    def pages(self, path, key):
        return list(self.iter_pages(path, key))


def write_bytes(zf, name, data, checksums):
    zf.writestr(name, data)
    checksums[name] = hashlib.sha256(data).hexdigest()


def write_jsonl(zf, name, rows, checksums):
    digest = hashlib.sha256()
    with zf.open(name, "w") as target:
        for row in rows:
            line = (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
            target.write(line); digest.update(line)
    checksums[name] = digest.hexdigest()


def backup_password():
    value = os.getenv("BELGINDO_BACKUP_PASSWORD")
    if value:
        return value
    try:
        import keyring
        value = keyring.get_password("BelgindoAttendBackup", "appwrite-backup")
        if value:
            return value
    except Exception:
        pass
    if not sys.stdin.isatty():
        raise RuntimeError("Password backup tidak tersedia. Simpan password di Windows Credential Manager dengan set_backup_password.py.")
    return getpass.getpass("Kata sandi enkripsi backup (min. 14 karakter): ")


def main():
    password = backup_password()
    if len(password) < 14:
        raise RuntimeError("Kata sandi backup minimal 14 karakter.")
    api = Appwrite()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_dir = Path(os.getenv("BELGINDO_BACKUP_DIR", HERE / "backups"))
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"Belgindo_Appwrite_{stamp}.zip.aes"
    checksums, table_summaries, file_summaries = {}, [], []

    tables = api.pages(f"/tablesdb/{DB}/tables", "tables")
    if not tables:
        raise RuntimeError("Tidak ada tabel yang ditemukan. Backup dibatalkan.")
    database_meta = api.request("GET", f"/tablesdb/{DB}").json()
    bucket = api.request("GET", f"/storage/buckets/{BUCKET}").json()

    with pyzipper.AESZipFile(output, "w", compression=pyzipper.ZIP_DEFLATED, compresslevel=6,
                             encryption=pyzipper.WZ_AES) as archive:
        archive.setpassword(password.encode("utf-8"))
        archive.setencryption(pyzipper.WZ_AES, nbits=256)
        write_bytes(archive, "database/database.json",
                    json.dumps(database_meta, ensure_ascii=False, indent=2).encode("utf-8"), checksums)
        for table in tables:
            table_id = table.get("$id") or table.get("tableId")
            if not table_id: continue
            detail = api.request("GET", f"/tablesdb/{DB}/tables/{table_id}").json()
            columns = api.pages(f"/tablesdb/{DB}/tables/{table_id}/columns", "columns")
            indexes = api.pages(f"/tablesdb/{DB}/tables/{table_id}/indexes", "indexes")
            meta = {"table": detail, "columns": columns, "indexes": indexes}
            write_bytes(archive, f"database/{table_id}/schema.json",
                        json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8"), checksums)
            digest = hashlib.sha256(); row_count = 0
            rows_member = f"database/{table_id}/rows.jsonl"
            with archive.open(rows_member, "w") as target:
                for row in api.iter_pages(f"/tablesdb/{DB}/tables/{table_id}/rows", "rows"):
                    line = (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
                    target.write(line); digest.update(line); row_count += 1
            checksums[rows_member] = digest.hexdigest()
            table_summaries.append({"id": table_id, "name": detail.get("name") or table_id, "rows": row_count})
            print(f"Tabel {table_id}: {row_count} baris")

        files = api.pages(f"/storage/buckets/{BUCKET}/files", "files")
        write_bytes(archive, "storage/bucket.json", json.dumps(bucket, ensure_ascii=False, indent=2).encode(), checksums)
        write_bytes(archive, "storage/files.json", json.dumps(files, ensure_ascii=False, indent=2).encode(), checksums)
        for item in files:
            file_id = item.get("$id")
            if not file_id: continue
            response = api.request("GET", f"/storage/buckets/{BUCKET}/files/{file_id}/download", stream=True)
            member = f"storage/objects/{file_id}"
            digest = hashlib.sha256()
            with archive.open(member, "w") as target:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        target.write(chunk); digest.update(chunk)
            checksums[member] = digest.hexdigest()
            file_summaries.append({"id": file_id, "name": item.get("name", file_id), "size": item.get("sizeOriginal", 0)})
            print(f"Storage {file_id}: selesai")

        manifest = {
            "format": "belgindo-appwrite-backup-v1", "createdAt": datetime.now(timezone.utc).isoformat(),
            "source": {"endpoint": BASE, "projectId": PROJECT, "database": DB, "bucket": BUCKET},
            "tables": table_summaries, "storageFiles": file_summaries,
            "checksums": checksums,
            "notes": "Contains employee personal data and documents. AES-256 encrypted ZIP; protect password separately."
        }
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    # Verifikasi arsip setelah ditutup sebelum dinyatakan berhasil.
    with pyzipper.AESZipFile(output, "r") as check:
        check.setpassword(password.encode("utf-8"))
        saved_manifest = json.loads(check.read("manifest.json"))
        for member, expected in saved_manifest.get("checksums", {}).items():
            digest = hashlib.sha256()
            with check.open(member, "r") as src:
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != expected:
                output.unlink(missing_ok=True)
                raise RuntimeError(f"Verifikasi checksum gagal: {member}")

    retention_days = int(os.getenv("BELGINDO_BACKUP_RETENTION_DAYS", "30"))
    if retention_days > 0:
        cutoff = time.time() - retention_days * 86400
        for old in output_dir.glob("Belgindo_Appwrite_*.zip.aes"):
            if old != output and old.stat().st_mtime < cutoff:
                old.unlink(missing_ok=True)
    print(f"\nBACKUP BERHASIL & CHECKSUM VALID: {output}")
    print(f"Tabel: {len(table_summaries)} | Baris: {sum(x['rows'] for x in table_summaries)} | File Storage: {len(file_summaries)}")
    print("Simpan kata sandi secara terpisah. Jangan kirim backup atau password melalui kanal umum.")


if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: sys.exit("Dibatalkan.")
    except Exception as exc: sys.exit(f"BACKUP GAGAL: {exc}")
