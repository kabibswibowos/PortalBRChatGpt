# 1.4.17 Checkpoint 3 — Monitoring server dan Desktop HR

## Implemented
- Added unauthenticated, read-only `health` action to Function `api`. It reports only API/database probe status and UTC timestamp; it never returns employee records or PII.
- Health action is evaluated before the normal authenticated-user requirement; all other actions still require the Appwrite user identity header.
- Added Desktop backend probes for Appwrite `/health`, TablesDB read access, real Function `api` execution health probe, and Storage bucket access.
- Added local FCM service-account presence indicator; explicitly labels it as configuration-only, not a successful live FCM test.
- Added Dashboard HR > Status Sistem dialog with asynchronous worker, per-component status, latency, and last-checked timestamp.
- Added deployment/permission notes for Function execution scope.

## Monitoring semantics
- HTTP 401/403/404 or missing API-key scope is reported as a failed/unavailable check, not proof that Appwrite is down.
- FCM status indicates only whether the local service-account file exists. Actual delivery counts are reported when HR sends a notice.

## Validation limits
- Python syntax and static checks passed.
- No live Appwrite Function execution or network checks were possible here.
- Windows GUI rendering and background worker behavior require a Windows test.
