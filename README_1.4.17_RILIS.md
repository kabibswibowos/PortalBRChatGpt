# Belgindo Attend 1.4.17 — Push, Monitoring, Backup

## Baseline and versions
- Based on `BelgindoAttend_1.4.16_Checkpoint4.zip`.
- Android `versionName=1.4.17`, `versionCode=27`.
- Appwrite remains the system of record; FCM is only a delivery channel.
- Database: `belgindo`; Storage bucket: `berkas`; project/endpoint defaults remain Singapore project `6b28d1ee00115d5b8027` / `https://sgp.cloud.appwrite.io/v1`.

## Deployment order
1. Back up the current Appwrite project before schema changes.
2. Run `APK/server/tambah_skema_appwrite.py` to create `fcm_devices` and its indexes.
3. Deploy `APK/server/functions/api` to existing Function `api`; grant only required TablesDB read/write and existing storage/users scopes. The new health probe requires database read access.
4. Configure Firebase Android app matching source applicationId `com.portalbr`. Add GitHub Actions secrets `BELGINDO_FCM_API_KEY`, `BELGINDO_FCM_APP_ID`, `BELGINDO_FCM_PROJECT_ID`, `BELGINDO_FCM_SENDER_ID` before building APK. Without these values, push client stays disabled and ordinary Appwrite app use remains available.
5. On HR Desktop, install `Desktop/requirements-fcm.txt`. Put the private Firebase service account JSON beside PortalHR as `fcm-service-account.json`, or set `BELGINDO_FCM_SERVICE_ACCOUNT`. Never include this JSON in source, APK, or shared ZIP.
6. Open Dashboard HR > Status Sistem. Confirm Appwrite API, Database, Function API, and Storage are healthy. FCM local configuration is only a presence check.
7. Send a test notification to a test employee and confirm Android receives it. Confirm in-app notice remains visible even if push fails.
8. Install backup dependencies from `APK/server/requirements-backup.txt`; run `backup_appwrite.py`, store password separately, and verify backup output.
9. Test restore only into a separate empty project/database/bucket before relying on it for disaster recovery.

## Backup schedule
- Appwrite free-plan scheduled Functions are not assumed. Use `APK/server/setup_backup_task.ps1` to register the daily Windows Task Scheduler job under the current Windows account.
- Store the backup password in the same Windows user's Credential Manager using `set_backup_password.py`; `setup_backup_task.ps1` registers a daily 02:00 task (runs while that user is logged in). Do not put the password in `.bat`, source control, or command history.
- Retention defaults to 30 days (`BELGINDO_BACKUP_RETENTION_DAYS`). Backups are AES-256 encrypted and contain employee PII/documents.

## Known limitations / go-live gates
- FCM cannot work until Firebase app config and private service-account credentials are supplied by the project owner.
- Push delivery is currently initiated by HR Desktop when it publishes an in-app notice/SP. Not every workflow event (e.g. every server-side approval or mandor event) has been wired to push yet.
- Backup/restore scripts require `pyzipper`; this runtime did not have the package, so encrypted archive creation and restore were not executed here.
- No live Appwrite test, Android Gradle build, or Windows GUI test was performed in this environment.
- Backup restore requires a blank target database; it will not overwrite production data.
- The current HR operator audit identity still depends on configured operator/OS identity, not a fully verified per-user HR login.
