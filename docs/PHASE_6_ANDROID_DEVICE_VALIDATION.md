# Phase 6 — Android device and Guardian lifecycle validation

## Scope and evidence rules

This document separates JVM policy tests, Android emulator instrumentation, and
physical-device checks. A passing APK build or emulator run does not establish
real-device permission, battery, reboot, or manufacturer behavior.

Use a dedicated test device and synthetic account. Do not upload actual personal
application usage. Record only manufacturer, model, Android version/API, app
version/build commit, test ID, status, and a short non-sensitive result. Never
record serial numbers, IMEI, usernames, account identifiers, passwords, tokens,
private messages, or app-by-app usage. Redact Logcat before sharing it.

## Current run record

| Evidence | Result | Detail |
|---|---|---|
| Physical/emulator discovery | **Blocked — no device attached** | `adb devices -l` returned the device-list header with no entries. `adb` is available in the configured Android SDK. |
| Local Android unit tests | **PASS** | `testDebugUnitTest`: 87 tests, 0 failures; JDK 17. |
| Debug and instrumentation APK compilation | **PASS** | `assembleDebug assembleDebugAndroidTest`: BUILD SUCCESSFUL. |
| Android instrumentation execution | **Not run locally; pending hosted CI** | The workflow runs the existing Compose login UI instrumentation test on an API 35 x86_64 emulator. This is emulator evidence only. |
| Physical Guardian session | **Not run** | Requires a user-controlled, authorized physical Android device. No permission settings were changed. |

### Automated evidence log

| Test ID | Preconditions / check | Expected result | Actual result | Status | Evidence level |
|---|---|---|---|---|---|
| AUTO-UT-01 | Guardian policy tests | Missing Usage Access, OFF mode, withdrawn consent, missing session, or deletion-pending state blocks reads/enforcement/sync; transient retries stop after the configured cap. | Passed as part of 87 tests; 0 failures. | Pass | JVM unit test |
| AUTO-UT-02 | UsageStatsRepository called with Usage Access absent | Returns an empty snapshot without querying Android UsageStatsManager. | Passed; verifies no UsageStatsManager request. | Pass | JVM unit test |
| AUTO-UT-03 | Usage repository called while deletion cleanup is pending | Local collection, pending sync, and direct upload return an error without DAO/network access. | Passed; verifies no DAO/network calls. | Pass | JVM unit test |
| AUTO-UT-04 | Usage repository records while Usage Access is absent | Returns an error without inserting a local usage record. | Passed; verifies no DAO insert. | Pass | JVM unit test |
| AUTO-IT-01 | Existing `LoginScreenTest` on the configured API 35 emulator | Authentication screen renders its expected controls. This does not test Guardian permission behavior. | Pending hosted run. | Pending | Android emulator instrumentation |

## Repeatable physical-device session

### Device and build record

| Field | Value |
|---|---|
| Manufacturer / model | Not recorded — no device attached |
| Android version / API | Not recorded — no device attached |
| App version / build commit | Not installed |
| Test account | Synthetic account only; do not record its identifier here |
| Session date and tester | Fill in during the manual device session |

### Install and launch

1. Confirm the target with `adb devices -l`. Proceed only when the intended
   physical device is listed as `device` and no unintended device is attached.
2. Build from the project root:

   ```powershell
   cd android
   .\gradlew.bat testDebugUnitTest assembleDebug
   .\gradlew.bat installDebug
   ```

   The APK is `android/app/build/outputs/apk/debug/app-debug.apk`.
3. Launch the app from its icon or with:

   ```powershell
   adb shell am start -n com.mindfulai.studentwellbeing/.presentation.MainActivity
   ```

4. Record manufacturer, model, Android/API level, app version, and the source
   commit only. Do not capture device identifiers.

## Manual cases

For every row, fill the actual result and date after the test. Do not change
system permissions automatically or treat an emulator as physical-device proof.

| ID | Preconditions and steps | Expected result | Actual result / status | Evidence level |
|---|---|---|---|---|
| PD-A — Initial state | Fresh install on a dedicated test device. Leave Usage Access disabled and Guardian mode OFF. Launch Home, Focus, and Guardian screens. | No UsageStats query returns personal app usage; displayed usage remains empty; no usage upload occurs. Guardian mode remains OFF. | Not run — no physical device attached. | Physical device required |
| PD-B — Explicit permission | In the app, grant the device-usage purpose only if cloud sync is part of this session. Manually open Android Settings and grant Usage Access. Return to the app. If testing enforcement, choose a Guardian mode, then explicitly enable the MINDFUL AI Accessibility service in Settings and enable Strict mode. | UI reflects the current permission state after resume. Usage reading begins only after Usage Access. Enforcement requires a selected mode, selected app, Strict mode, Usage Access, and the user-enabled service. Cloud upload additionally requires explicit active device-usage consent and an authenticated session. | Not run — no physical device attached. | Physical device required |
| PD-C — Revoke permissions and consent | Revoke Usage Access in Android Settings; disable the Accessibility service; set Guardian mode OFF; withdraw device-usage consent in the app/web privacy controls. Restore network connectivity and wait through a scheduled interval if background work is available. | UI refreshes on resume. Usage reads/enforcement stop; withdrawn or pre-withdrawal queued records do not upload; only the device-usage work is cancelled. Other consent purposes remain unchanged. | Not run — no physical device attached. | Physical device required |
| PD-D — Background and battery | With a synthetic account, permitted device-usage consent, Usage Access, and explicit Guardian mode, send the app to background, lock the screen, test ordinary background execution, then battery saver/restricted background mode and a device restart. | Delays/restrictions are communicated or safely tolerated; no duplicate unique periodic job appears; no upload proceeds after permission/consent/deletion gate closes. OEM-specific behavior is recorded without assuming it. | Not run — no physical device attached. | Physical device / manufacturer required |
| PD-E — Network recovery | With permitted sync configured, run one sync while online; disable networking; attempt a sync; restore networking. Repeat after withdrawing consent while offline. | A permitted transient failure remains retryable with bounded backoff and no uncontrolled duplicate scheduling. Once consent is withdrawn, reconnection does not send the denied usage data. | Not run — no physical device attached. | Physical device required |
| PD-F — Account deletion | Use only a disposable synthetic account. Confirm account deletion in-app. Inspect Guardian controls after success; if device cleanup is incomplete, verify the warning and pending gate. | Confirmed deletion clears local session/data; cleanup-pending state blocks monitoring, workers, and uploads; no job restarts. Server failure must keep local data/session. | Not run — no physical device attached. | Physical device plus isolated test backend |

## Test commands

From the project root on Windows:

```powershell
cd android
.\gradlew.bat testDebugUnitTest
.\gradlew.bat assembleDebug
.\gradlew.bat connectedDebugAndroidTest
```

`connectedDebugAndroidTest` requires an attached authorized device or running
emulator. Hosted CI runs it only in a disposable API 35 emulator job. Never
include serials or other device identifiers in an issue, PR, screenshot, or log.

## Implementation boundary and known limitation

The navigable MINDFUL AI Guardian screen currently performs an explicit
foreground sync through the app's normal authenticated repository. The separate
`GuardianSyncWorker` and legacy `com.mindfulcampus.guardian.GuardianViewModel`
contain a unique periodic scheduling path; they are not wired into the current
main navigation screen. The Worker is guarded against missing Usage Access,
consent, session, disabled Guardian mode, and deletion-pending state. Do not
describe the main app as providing verified periodic background sync until the
worker is integrated with the main encrypted session and a physical-device
session validates its lifecycle.

WorkManager retry counts are capped per execution, with its exponential backoff
and periodic interval retained. The API does not currently expose an
idempotency key for usage uploads, so an ambiguous network timeout after server
acceptance can still make an at-least-once retry duplicate a server record. This
remains a server-contract limitation; this milestone does not change that API.
