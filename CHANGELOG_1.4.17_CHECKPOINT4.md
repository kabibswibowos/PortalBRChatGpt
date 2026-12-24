# 1.4.17 Checkpoint 4 — Backup, restore, audit, and release package

## Implemented
- Added encrypted Appwrite export for all TablesDB tables, columns, indexes, rows, Storage bucket metadata, file metadata, and file bytes.
- Backup archives use AES-256 WinZip encryption via `pyzipper`; password is prompted or supplied through a protected environment variable. Password/API keys/service accounts are never written to the archive.
- Added manifest with source project/database/bucket, counts, timestamps, and SHA-256 checksums for every archived member.
- Backup validates every checksum after writing and supports a configurable 30-day local retention policy.
- Added restore utility that verifies all checksums before mutation, requires an explicit typed confirmation, and refuses non-empty target database/bucket.
- Added Windows backup runner and deployment documentation. Appwrite scheduled Functions are not assumed available on the user's plan; Windows Task Scheduler is documented as the scheduler option.
- Android version metadata advanced to versionCode 27 / versionName 1.4.17.
- Excluded all API keys, service-account JSON, and backup passwords from source ZIP.

## Full release scope
- FCM device registry and account-switch deactivation.
- Android FCM registration/receiver and HR Desktop FCM HTTP v1 delivery after durable Appwrite notice creation.
- Dashboard HR monitoring for Appwrite API, TablesDB, Function API health probe, Storage, and local FCM configuration.
- Encrypted database + storage backup and guarded restore.

## Validation results
- Python syntax compilation passed for Desktop, Function API, schema, backup, and restore scripts.
- Static integration assertions passed.
- Appwrite health monitoring mock test passed for API, database, Function API, and Storage checks.
- Android manifest XML parsed successfully.
- Final ZIP integrity passed.

## Not verified in this environment
- Android/Gradle build and real-device notification permission/background delivery.
- Live Firebase token registration and FCM HTTP v1 delivery (Firebase app config/service account not supplied).
- Windows PySide6 GUI runtime.
- Live Appwrite schema deployment, Function execution, backup, or restore.
- AES archive execution could not be run here because `pyzipper` is not installed in the execution environment; install `APK/server/requirements-backup.txt` before using backup/restore.
