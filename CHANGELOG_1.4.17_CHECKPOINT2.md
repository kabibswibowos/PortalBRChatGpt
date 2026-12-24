# 1.4.17 Checkpoint 2 — Android FCM client + HR Desktop delivery

## Implemented
- Added Firebase Messaging SDK dependency without enabling the Google Services Gradle plugin; FirebaseOptions are initialized from build-time environment values so no secret/config JSON is bundled in source.
- Added `PushMessagingService` for token refresh and incoming notification display.
- Added local installation ID and authenticated token registration/unregistration through the Appwrite Function API.
- Token registration runs for active employee home sessions; logout attempts to deactivate the device registration before deleting the Appwrite session.
- Server registration now deactivates any prior account registration using the same installation ID, preventing notifications for a previous account after account switching.
- Added GitHub Actions build secrets for Firebase app configuration. Empty values leave push disabled without breaking normal Appwrite use.
- HR Desktop can send FCM HTTP v1 messages after durable Appwrite notification creation. It loads service-account JSON from a local path/environment variable; credentials are not packaged.
- Global notices are sent to active employees' active device registrations; personal notices/SP are sent only to the target UID.
- Invalid/unregistered FCM tokens are deactivated. HR UI reports when push is skipped or how many devices succeeded/failed.

## Configuration required outside source
- Firebase Android app configuration for applicationId `com.portalbr` must be supplied as build environment/secrets.
- HR Desktop requires `google-auth` and a private Firebase service-account JSON file with FCM send permission.

## Validation limits
- Python syntax/static checks and ZIP integrity are checked in this checkpoint.
- No Firebase project credentials were supplied, so actual FCM token generation/delivery cannot be tested here.
- Android APK was not built in this environment; device notification permission/background behavior must be verified on a real Android device.
