#!/usr/bin/env python3
"""Restore encrypted Appwrite backup into an EMPTY target database and bucket."""
from __future__ import annotations
import argparse, getpass, hashlib, json, os, sys
from pathlib import Path
import requests
import pyzipper

BASE = os.getenv("APPWRITE_ENDPOINT", "https://sgp.cloud.appwrite.io/v1").rstrip("/")
HERE = Path(__file__).resolve().parent


def read_key():
    path = Path(os.getenv("APPWRITE_API_KEY_FILE", HERE / "apikey.txt"))
    if not path.is_file(): raise RuntimeError(f"File API key tidak ditemukan: {path}")
    key = path.read_text(encoding="utf-8-sig").strip()
    if not key: raise RuntimeError("File API key kosong.")
    return key


def q(method, values): return json.dumps({"method": method, "values": values}, separators=(",", ":"))


class Target:
    def __init__(self, project, database, bucket):
        self.project, self.database, self.bucket = project, database, bucket
        self.headers = {"X-Appwrite-Project": project, "X-Appwrite-Key": read_key()}

    def req(self, method, path, **kwargs):
        r = requests.request(method, BASE + path, headers=self.headers, timeout=90, **kwargs)
        if r.status_code >= 400:
            try: msg = r.json().get("message", r.text)
            except Exception: msg = r.text
            raise RuntimeError(f"{method} {path}: HTTP {r.status_code}: {str(msg)[:300]}")
        return r

    def pages(self, path, key):
        rows, offset = [], 0
        while True:
            r = self.req("GET", path, params={"queries[]": [q("limit", [100]), q("offset", [offset])]})
            page = r.json().get(key) or []; rows.extend(page)
            if len(page) < 100: return rows
            offset += len(page)


def verify_archive(archive, manifest):
    for member, expected in manifest.get("checksums", {}).items():
        digest = hashlib.sha256()
        with archive.open(member, "r") as src:
            for chunk in iter(lambda: src.read(1024 * 1024), b""): digest.update(chunk)
        if digest.hexdigest() != expected:
            raise RuntimeError(f"Checksum tidak cocok: {member}")


def create_schema(target, table_id, meta):
    table = meta["table"]
    target.req("POST", f"/tablesdb/{target.database}/tables", json={
        "tableId": table_id, "name": table.get("name") or table_id,
        "permissions": table.get("permissions") or table.get("$permissions") or [],
        "enabled": table.get("enabled", True)})
    for col in meta.get("columns", []):
        typ = col.get("type")
        if not typ: continue
        payload = {k: col[k] for k in ("key", "required", "array", "size", "default", "min", "max", "elements", "format", "x", "y") if k in col}
        target.req("POST", f"/tablesdb/{target.database}/tables/{table_id}/columns/{typ}", json=payload)
    for idx in meta.get("indexes", []):
        payload = {k: idx[k] for k in ("key", "type", "attributes", "orders", "lengths") if k in idx}
        target.req("POST", f"/tablesdb/{target.database}/tables/{table_id}/indexes", json=payload)


def restore(args):
    password = getpass.getpass("Kata sandi backup: ")
    target = Target(args.target_project, args.target_database, args.target_bucket)
    with pyzipper.AESZipFile(args.backup, "r") as archive:
        archive.setpassword(password.encode("utf-8"))
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("format") != "belgindo-appwrite-backup-v1":
            raise RuntimeError("Format backup tidak dikenal.")
        verify_archive(archive, manifest)
        existing_tables = target.pages(f"/tablesdb/{target.database}/tables", "tables")
        if existing_tables:
            raise RuntimeError("Database target tidak kosong. Restore dibatalkan agar data lama tidak tertimpa.")
        try:
            existing_files = target.pages(f"/storage/buckets/{target.bucket}/files", "files")
            if existing_files:
                raise RuntimeError("Bucket target tidak kosong. Restore dibatalkan.")
            bucket_exists = True
        except RuntimeError as exc:
            if "HTTP 404" not in str(exc): raise
            bucket_exists = False
        if not bucket_exists:
            bucket = json.loads(archive.read("storage/bucket.json"))
            payload = {k: bucket[k] for k in ("bucketId", "name", "permissions", "fileSecurity", "enabled", "maximumFileSize", "allowedFileExtensions") if k in bucket}
            payload["bucketId"] = args.target_bucket
            payload["name"] = payload.get("name") or args.target_bucket
            target.req("POST", "/storage/buckets", json=payload)

        tables = manifest.get("tables", [])
        for item in tables:
            table_id = item["id"]
            meta = json.loads(archive.read(f"database/{table_id}/schema.json"))
            create_schema(target, table_id, meta)
            count = 0
            with archive.open(f"database/{table_id}/rows.jsonl", "r") as src:
                for raw in src:
                    if not raw.strip(): continue
                    row = json.loads(raw)
                    data = row.get("data", {k: v for k, v in row.items() if not k.startswith("$")})
                    row_id = row.get("$id") or row.get("rowId")
                    permissions = row.get("permissions") or row.get("$permissions") or []
                    target.req("POST", f"/tablesdb/{target.database}/tables/{table_id}/rows",
                               json={"rowId": row_id, "data": data, "permissions": permissions})
                    count += 1
            print(f"Pulih tabel {table_id}: {count} baris")

        files = json.loads(archive.read("storage/files.json"))
        for item in files:
            file_id = item.get("$id")
            if not file_id: continue
            member = f"storage/objects/{file_id}"
            with archive.open(member, "r") as src:
                target.req("POST", f"/storage/buckets/{target.bucket}/files",
                    data={"fileId": file_id,
                          "permissions[]": item.get("permissions") or item.get("$permissions") or []},
                    files={"file": (item.get("name") or file_id, src, item.get("mimeType") or "application/octet-stream")})
            print(f"Pulih Storage: {file_id}")
    print("RESTORE SELESAI. Verifikasi aplikasi dan data sebelum mengalihkan penggunaan produksi.")


def main():
    parser = argparse.ArgumentParser(description="Restore encrypted Belgindo Appwrite backup to an empty target.")
    parser.add_argument("backup", help="Path ZIP AES backup")
    parser.add_argument("--target-project", required=True)
    parser.add_argument("--target-database", required=True)
    parser.add_argument("--target-bucket", required=True)
    args = parser.parse_args()
    print("PERINGATAN: proses akan membuat tabel, baris, dan file di target.")
    expected = f"RESTORE {args.target_project}/{args.target_database}/{args.target_bucket}"
    if input(f"Ketik persis '{expected}' untuk melanjutkan: ").strip() != expected:
        raise RuntimeError("Konfirmasi tidak cocok. Restore dibatalkan.")
    restore(args)


if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: sys.exit("Dibatalkan.")
    except Exception as exc: sys.exit(f"RESTORE GAGAL: {exc}")
