# Belgindo Attend 1.4.15 — Checkpoint 1

## Scope
Employee lifecycle management in Desktop HR + Appwrite.

## Implemented
- Added lifecycle transitions: active, leave, inactive, terminated.
- Requires a non-empty reason and effective date (defaults to current WIB date).
- Prevents applicant stages (pending/invited/face_ready) from bypassing recruitment workflow.
- Terminated employees cannot be reactivated through this ordinary status editor.
- Lifecycle changes preserve the employee row and historical attendance/documents; no deletion is performed.
- Lifecycle transition writes an append-only audit_log row with previous/new status, reason, effective date, operator, and timestamp.
- Termination clears device binding and coordinator role.
- Desktop HR employee status editor exposes the lifecycle statuses and asks for a reason when changing status.
- Android versionCode advanced to 25; versionName remains 1.4.15.

## Validation performed
- Python syntax compilation passed for Desktop Python modules and Appwrite Function source.
- This checkpoint has not been built as an APK and has not been tested against the live Appwrite project or a physical device.

## Not yet implemented in this checkpoint
- Dedicated lifecycle history screen in APK and Desktop.
- Effective-date scheduling/automatic future transitions.
- Leave balance/leave workflow and attendance correction (later checkpoints).
- Full end-to-end integration tests.
