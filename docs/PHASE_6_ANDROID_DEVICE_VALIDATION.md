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

## Xiaomi physical session — 2026-12-25

[Issue #22](https://github.com/nadim-altaf/mindful-ai/issues/22) remains open.
Xiaomi M2007J20CI, Android 12 (API 31). Source checked at
`c51d7fcefa7a9567ee2494978e86dc6ead0691e2`. The installed debuggable APK
1.0 (code 1) matched the local debug APK by SHA-256. Gradle reported
`assembleDebug` up to date with `-PDEBUG_API_BASE_URL=http://127.0.0.1:8080/`.
ADB reverse TCP 8080 to 8080 was present. Launch and connectivity were
reported by the tester. No account requests or permission changes were made.

**Isolated physical run** — same Xiaomi, debug 1.0 (code 1) at
`15d5ebd95cfc79d5be4735399fd151afbe395617`. A temporary Gradle init script
set the debug applicationIdSuffix to `.guardianvalidation`. Both package IDs
and the instrumentation target were checked before running. No account,
grants or personal activity were needed. Both temporary packages were removed.
The original install remains on the earlier build.

| Case | Physical evidence |
|---|---|
| PD-A | **PHYSICAL DEVICE — PASSED** for the isolated clean-install gates. Usage Access and Accessibility disabled, mode OFF, enforcement false, empty usage. Authenticated screen and network checks **NOT TESTED**. |
| PD-B | **PHYSICAL DEVICE — PASSED** for existing settings only on the original install. AppOps allowed Usage Access and Android listed Guardian as enabled. Grant flow, enforcement and sync **NOT TESTED**. |
| PD-C | **NOT TESTED**. Revoke each permission and consent separately on a dedicated synthetic setup. |
| PD-D | **PHYSICAL DEVICE — PASSED** for WorkManager KEEP and cancellation only. Three delayed enqueues under one temporary name retained the first ID and cancellation left zero active. Both Guardian tests passed again after stopping the isolated process. No sync ran. Screen lock, OEM restrictions, battery saver, active work recovery and reboot **NOT TESTED**. |
| PD-E | **NOT TESTED**. Offline recovery and duplicate prevention need isolated synthetic traffic. With ADB reverse, interrupt the isolated backend connection as well as testing network constraints. |
| PD-F | **BLOCKED** for the separate Compose dialog test. Two attempts stalled on the first case without a resumed test activity and were stopped. Actual server deletion and cleanup **NOT TESTED**. |
| PD-G | **NOT TESTED**. Logout and switching need two synthetic accounts. |

**AUTOMATED TEST — PASSED** — 25 focused JVM tests, included in 97 total
(0 failures, errors or skips). GuardianUploadConsentTest (10),
UsageRepositoryConsentTest (9), ConsentAwareCloudAccessTest (3),
LocalAccountDataCleanerTest (2) and LogoutConsentTest (1) cover denied access,
changes during lookup, withdrawal, pending cleanup, retry keys and bounded
backoff policy. Debug and instrumentation APKs built. No emulator ran locally.

To repeat the two Guardian platform tests on a clean disposable install with
both permissions off, run the following after installing matching app and test
APKs. Adjust the runner package for a suffixed test build. Never target a
personal installation.

```powershell
adb -d shell am instrument -w -e class com.mindfulcampus.guardian.GuardianPlatformTest com.mindfulai.studentwellbeing.test/androidx.test.runner.AndroidJUnitRunner
```

## Issue #22 after [PR #36](https://github.com/nadim-altaf/mindful-ai/pull/36)

Integration `a582b2b99b4e1d6965509b0dcdeb7e8a56098472` has the same tree as
the tested PR head. The earlier Xiaomi results above still apply within
their stated limits. No new app installation, permission changes or real
account actions were performed in this follow-up.

| Evidence | Result |
|---|---|
| AUTOMATED TEST — PASSED | 97 Android JVM tests, zero failures or skips. Debug and instrumentation APKs built. Permission, deletion, three-retry cap and unique-work policy coverage includes the five suites above. |
| AUTOMATED TEST — PASSED | 14 focused FastAPI tests in `test_api.py` and `test_client_payload_contracts.py` with disposable SQLite. A separate loopback run with two synthetic accounts verified one row on replay, 403 after withdrawal, separate ownership of the same key, deletion leaving the other account's row intact and 401 for the deleted session. |
| EMULATOR — PASSED | [PR head CI](https://github.com/nadim-altaf/mindful-ai/actions/runs/51651626612) passed the API 35 instrumentation job. This does not resolve the Xiaomi dialog stall. |
| PHYSICAL DEVICE — PASSED (transport only) | Xiaomi M2007J20CI, Android 12/API 31. Device shell GET `/api/ready` returned 200, lost connectivity when the temporary reverse route was removed, then returned 200 after remapping. Port 18082 was removed afterward. The normal 8080 route was untouched. No Guardian worker or upload was exercised by this probe. |

### One remaining physical session

Use a dedicated synthetic-only Android profile or a clean test handset.
A different APK ID alone does **not** isolate usage history. If isolation
cannot be verified, stop before granting permissions. Use the debug 1.0
(code 1) `.guardianvalidation` build for `http://127.0.0.1:18082/` prepared
at the merge above. Keep the existing app and its backend out of this session.
Start a new disposable loopback backend using the temporary database and
empty model directory safeguards in `frontend/e2e/database_guard.py` and
`run.mjs`. Reverse only an unused device port 18082 to that server.
Verify readiness and prepare two synthetic accounts. Retain no payloads or IDs.

1. **PD-A/B — physically testable.** Sign in with both grants off. Inspect
   Home, Focus and Guardian. Enable Usage Access, then Accessibility separately,
   checking the UI on each return. Enable a mode and Strict Mode. Verify no
   upload before granting device-usage consent. **Blocked** for a positive
   selected-app overlay on a fresh install. Guardian and Focus define
   `setAppLimit` in their view models but neither screen calls it. Do not seed
   private preferences or count the Strict Mode switch as an overlay test.
2. **PD-D/E — physically testable.** Grant device-usage consent and verify one
   sync. Lock/unlock, background, restrict battery use, restore normal settings
   and reboot. Reconnect ADB and restore the test route after reboot. Observe
   a real scheduled execution and check for duplicate work. Allow a six-hour
   interval plus OEM delays. Interrupt the test route during a synthetic sync,
   restore it and check one server row per logical record. Test Android's
   offline constraint separately. An interrupted route alone cannot prove it.
3. **PD-C/E — physically testable.** Revoke Accessibility and Usage Access
   individually, restoring each before the next check. Confirm enforcement
   stops without Accessibility and reads and uploads stop without Usage Access.
   Switch mode OFF and check periodic cancellation. Repeat the outage with
   cloud consent withdrawn locally. Reconnect and confirm no denied replay,
   including after re-consent. Local-only reading has a separate permission gate.
4. **PD-G/F — physically testable with disposable accounts only.** Log out
   with a pending synthetic record, switch accounts and check isolation.
   Try deletion offline, confirm no success or local wipe, reconnect and retry.
   Confirm cleared data, invalid session and no restarted sync. Login identity
   remains. Record unresolved dialog or cleanup failures as blocked. Remove
   only test packages, temporary forwarding and disposable infrastructure.

Use the evidence template below for each check. Leave unobserved outcomes
pending, including other manufacturers. Keep #22 open.

## Historical Phase 6 run record

| Evidence | Result | Detail |
|---|---|---|
| Physical/emulator discovery | **Not run** | `adb` is not available in the current shell PATH; no attached device or emulator is claimed. |
| Local Android unit tests | **PASS** | `testDebugUnitTest`: 91 tests, 0 failures; JDK 17. |
| Debug and instrumentation APK compilation | **PASS** | `assembleDebug assembleDebugAndroidTest`: BUILD SUCCESSFUL. |
| Android instrumentation execution | **Not run locally; pending hosted CI** | The workflow runs the existing Compose login UI instrumentation test on an API 35 x86_64 emulator. This is emulator evidence only. |
| Physical Guardian session | **Not run** | Requires a user-controlled, authorized physical Android device. No permission settings were changed. |

The Phase 6 closure audit found no attached device using the configured SDK's
`adb devices -l`. The local JVM suite passed 93 tests and both APKs built.
[Hosted integration CI](https://github.com/nadim-altaf/mindful-ai/actions/runs/51292667979)
passed all five jobs after retrying an Android dependency download that
initially received HTTP 429 from Maven Central. The emulator job exercises
the login screen only. The local logging regression tests are included in the
93-test count and have not been run on hosted CI.

### Automated evidence log

| Test ID | Preconditions / check | Expected result | Actual result | Status | Evidence level |
|---|---|---|---|---|---|
| AUTO-UT-01 | Guardian policy tests | Missing Usage Access, OFF mode, withdrawn consent, missing session, or deletion-pending state blocks reads/enforcement/sync; transient retries stop after the configured cap. | Passed as part of 91 tests; 0 failures. | Pass | JVM unit test |
| AUTO-UT-02 | UsageStatsRepository called with Usage Access absent | Returns an empty snapshot without querying Android UsageStatsManager. | Passed; verifies no UsageStatsManager request. | Pass | JVM unit test |
| AUTO-UT-03 | Usage repository called while deletion cleanup is pending | Local collection, pending sync, and direct upload return an error without DAO/network access. | Passed; verifies no DAO/network calls. | Pass | JVM unit test |
| AUTO-UT-04 | Usage repository records while Usage Access is absent | Returns an error without inserting a local usage record. | Passed; verifies no DAO insert. | Pass | JVM unit test |
| AUTO-UT-05 | An upload times out after persisting an aggregate row, then the pending queue retries it | The same UUID is sent again and the original local row is marked synchronized after success. | Passed in the 91-test local JVM suite. | Pass | JVM unit test |
| AUTO-IT-01 | `LoginScreenTest` on the configured API 35 emulator | Authentication screen renders its expected controls. This does not test Guardian permission behavior. | Test now exercises stateless screen content directly; instrumentation APK assembled locally. Hosted rerun pending. | Pending | Android emulator instrumentation |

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

1. Confirm the intended physical device in Android Studio's device selector.
   Disconnect unintended devices before installing. Do not save the device list.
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

The original result column below belongs to Phase 6. Record each new session
separately using the evidence template. Do not change
system permissions automatically or treat an emulator as physical-device proof.

| ID | Preconditions and steps | Expected result | Actual result / status | Evidence level |
|---|---|---|---|---|
| PD-A — Initial state | Fresh install on a dedicated test device. Leave Usage Access disabled and Guardian mode OFF. Launch Home, Focus, and Guardian screens. | No UsageStats query returns personal app usage; displayed usage remains empty; no usage upload occurs. Guardian mode remains OFF. | Not run — no physical device attached. | Physical device required |
| PD-B — Explicit permission | In the app, grant the device-usage purpose only if cloud sync is part of this session. Manually open Android Settings and grant Usage Access. Return to the app. If testing enforcement, choose a Guardian mode, then explicitly enable the MINDFUL AI Accessibility service in Settings and enable Strict mode. | UI reflects the current permission state after resume. Usage reading begins only after Usage Access. Enforcement requires a selected mode, selected app, Strict mode, Usage Access, and the user-enabled service. Cloud upload additionally requires explicit active device-usage consent and an authenticated session. | Not run — no physical device attached. | Physical device required |
| PD-C — Revoke permissions and consent | Revoke Usage Access in Android Settings; disable the Accessibility service; set Guardian mode OFF; withdraw device-usage consent in the app/web privacy controls. Restore network connectivity and wait through a scheduled interval if background work is available. | UI refreshes on resume. Usage reads/enforcement stop; withdrawn or pre-withdrawal queued records do not upload; only the device-usage work is cancelled. Other consent purposes remain unchanged. | Not run — no physical device attached. | Physical device required |
| PD-D — Background and battery | With a synthetic account, permitted device-usage consent, Usage Access, and explicit Guardian mode, send the app to background, lock the screen, test ordinary background execution, then battery saver/restricted background mode and a device restart. | Delays/restrictions are communicated or safely tolerated; no duplicate unique periodic job appears; no upload proceeds after permission/consent/deletion gate closes. OEM-specific behavior is recorded without assuming it. | Not run — no physical device attached. | Physical device / manufacturer required |
| PD-E — Network recovery | With permitted sync configured, run one sync while online; disable networking; attempt a sync; restore networking. Repeat after withdrawing consent while offline. | A permitted transient failure remains retryable with bounded backoff and no uncontrolled duplicate scheduling. Once consent is withdrawn, reconnection does not send the denied usage data. | Not run — no physical device attached. | Physical device required |
| PD-F — Account deletion | Use only a disposable synthetic account. Confirm Delete my data in-app. The login identity is retained. Inspect Guardian controls after success; if device cleanup is incomplete, verify the warning and pending gate. | Confirmed deletion clears local session/data; cleanup-pending state blocks monitoring, workers, and uploads; no job restarts. Server failure must keep local data/session. | Not run — no physical device attached. | Physical device plus isolated test backend |
| PD-G — Logout and account switching | With two disposable synthetic accounts, log out of the first, then sign into the second. Reopen the app and check the consent and Guardian controls. | The first session and its pending uploads cannot be used by the second account. Collection and upload remain disabled until the second account explicitly grants the required consent. | Not run — physical device required. | Physical device plus isolated test backend |

### Evidence record

Copy one blank record per case into the approved evidence location. Mark unrun
cases as pending and record only non-sensitive observations. Emulator results
must be labeled as emulator evidence and cannot satisfy physical-device cases.
Do not include serial numbers, account identifiers, credentials, screenshots of
personal usage, or raw logs.

| Field | Entry |
|---|---|
| Evidence level | Physical device / emulator |
| Manufacturer and model | |
| Android version and API level | |
| App build / commit SHA | |
| Test case ID | |
| Result | Pass / fail / pending |
| Non-sensitive notes | |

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

## Implementation boundary and known limitations

The current Guardian and Focus screens now reconcile one unique six-hour
WorkManager job when consent, Guardian mode, permission, and the encrypted main
session change. The Hilt Worker uses the main app's `MindfulAiApi`, encrypted
`TokenDataStore`, standard `TokenAuthenticator` refresh coordination, and
`UsageRepository`. It sends no token or aggregate in WorkManager input data.
The Worker checks server consent before reading usage, and local consent,
Usage Access, session, Guardian mode, and deletion-pending state before
collection and again before upload. Logout, consent withdrawal, permission/mode
reconciliation, and confirmed deletion cancel the unique Guardian job.
The worker also rechecks its eligibility inside the queue's consent gate before
each upload. Closing a gate stops the remaining batch; already accepted requests
are reconciled by retrying the same persisted key.

Each pending Room row has a UUID persisted before its first upload. FastAPI
stores the key per user under a database unique index, replays the original ID
for identical retries, and rejects payload changes under the same key with
HTTP 409. The Android migration adds a nullable key for existing rows; the
backend Alembic migration preserves historical usage rows. Older clients remain
accepted without a key and therefore have no duplicate suppression guarantee.
Transient retries are bounded per scheduled execution and use WorkManager's
exponential backoff; the next periodic interval can attempt again.

JVM tests and hosted instrumentation do not verify physical Android permission
screens, actual background execution under Doze, OEM power restrictions, reboot
restoration, or battery impact. The historical Phase 6 emulator instrumentation test covered
only the login screen. Issue #22 remains open until these physical-device checks
are performed with an authorized device. The legacy standalone Guardian
foreground client still omits idempotency keys; it is not used by the main
periodic Worker and remains accepted only for backward compatibility.
