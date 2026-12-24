#!/usr/bin/env python3
"""Store backup encryption password in the current Windows user's Credential Manager."""
import getpass
import keyring

first = getpass.getpass("Password backup baru (min. 14 karakter): ")
second = getpass.getpass("Ulangi password backup: ")
if len(first) < 14 or first != second:
    raise SystemExit("Password terlalu pendek atau tidak sama.")
keyring.set_password("BelgindoAttendBackup", "appwrite-backup", first)
print("Password tersimpan di Credential Manager untuk akun Windows ini.")
