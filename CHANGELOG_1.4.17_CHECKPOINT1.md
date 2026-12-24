# 1.4.17 Checkpoint 1 — FCM device registry API

## Implemented
- Added Appwrite TablesDB table `fcm_devices` with per-installation records, UID, FCM token, platform, app version, active flag, and timestamps.
- Added unique index on `(uid, installationId)` to make registration idempotent for an installation.
- Added authenticated `register_fcm_token` API action. UID is taken only from Appwrite's trusted `x-appwrite-user-id` header; body UID is ignored.
- Added `unregister_fcm_token` API action. Deactivation preserves the token record for audit/history but marks it inactive.
- Registration is limited to active employee accounts and Android platform.
- Token values are not written into audit metadata. Registration/unregistration actions record installation ID and non-sensitive metadata.
- Replaced the previous placeholder response `stored=false` with actual TablesDB persistence.

## Not yet implemented
- Android Firebase Messaging dependency/service and token refresh callback (Checkpoint 2).
- Server-side FCM message delivery (Checkpoint 2).
- Monitoring and backup (Checkpoints 3–4).

## Deployment
1. Back up Appwrite database before schema changes.
2. Run `APK/server/tambah_skema_appwrite.py` using the admin key stored locally.
3. Deploy updated `APK/server/functions/api` to existing Appwrite Function `api`.
4. Do not expect push delivery yet; this checkpoint only stores/revokes device tokens.

## Validation
- Python syntax compilation and static source assertions passed.
- ZIP integrity passed.
- No live Appwrite deployment or integration test was performed.
