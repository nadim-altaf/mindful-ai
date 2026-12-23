# Phase 6 — Integration and closure verification

## Closure record

The integration baseline is `8e565ee0ee469d67ec60577a0870a0cfb01311ca`
on `phase-6/android-device-validation`. It contains the integration foundation
([#18](https://github.com/nadim-altaf/mindful-ai/pull/18)), API payload contracts
([#19](https://github.com/nadim-altaf/mindful-ai/pull/19)), browser E2E
([#21](https://github.com/nadim-altaf/mindful-ai/pull/21)), Android lifecycle
([#23](https://github.com/nadim-altaf/mindful-ai/pull/23)) and Guardian sync and
idempotency ([#25](https://github.com/nadim-altaf/mindful-ai/pull/25)). #18 and
#19 have merged into the Phase 4B branch. #21 merged into #19's branch, #23
merged into #21's branch, and #25 merged into #23's branch. The closure branch
contains the complete stack. Verify the resulting Phase 4B base after the
remaining stacked changes are integrated through the approved PR process.

The local closure audit ran 108 backend/ML tests, 33 frontend unit tests,
5 browser E2E tests and 93 Android unit tests. Frontend production, Android
debug and instrumentation APK builds succeeded. The Android logging change
in this closure work excludes exception messages and stack traces and adds
two regression tests. The hosted run for the baseline is
[run 51292667979](https://github.com/nadim-altaf/mindful-ai/actions/runs/51292667979).
Its first Android unit/build attempt hit Maven Central HTTP 429. The retry
passed all five jobs, including Android emulator instrumentation. The closure
branch runs its own CI for the logging change.

Physical testing remains pending under [#22](https://github.com/nadim-altaf/mindful-ai/issues/22).
No device was attached. The emulator runs the login screen test only. Complete
the device checklist in [Android validation](PHASE_6_ANDROID_DEVICE_VALIDATION.md)
using synthetic data, including permissions, withdrawal, background sync,
lock/unlock, process restart, reboot, battery restrictions, offline recovery,
duplicate prevention, account switching and deletion. Record actual results on
#22 without device identifiers or private data.

Phase 6 closes after the stacked PRs are reviewed and merged with passing CI,
the logging change is reviewed and verified in CI, and the physical-device
checklist is completed or its remaining limitations are explicitly accepted.
Automated verification alone does not establish physical-device behavior.

## Integration map

| Component | Integration boundary | Auth/privacy boundary | Automated coverage |
|---|---|---|---|
| React web | Axios uses `/api`; Vite development proxy / deployment web server forwards to FastAPI. Assessment submit calls `/consent`, `/surveys`, optionally `/lifestyle`, then `/predictions/run` with IDs returned by that submission. | Browser access token plus refresh cookie; per-purpose consent checked in UI and enforced by FastAPI. | Vitest covers consent-gated assessment-only and full submission behavior, exact returned record IDs, navigation and deletion handling. New Python contract tests compare Axios HTTP methods/paths with FastAPI routes. |
| Android | Retrofit `MindfulAiApi` uses Gradle-configured `BuildConfig.API_BASE_URL`; the unique periodic Guardian Worker invokes the same authenticated API and usage repository as foreground flows. | WorkManager receives no credentials. The Worker reads the encrypted main `TokenDataStore`, uses the normal auth interceptor/serialized token refresh, and rechecks local/server device-usage consent, Usage Access, Guardian mode, and deletion-pending state. | JVM tests cover token/session, consent, deletion, usage key persistence/retry, and Guardian gates. API 35 emulator CI runs a Compose login-screen test; physical permission, scheduler, Doze and OEM behavior still need device validation. |
| FastAPI | `/api` routes expose auth, consent, surveys/lifestyle, predictions, device usage, Companion, planner, counselor and admin operations. | Dependencies verify session/role; handlers enforce ownership, explicit assignments and consent; model registry/provenance gates individualized output. | Isolated TestClient API tests use a per-test in-memory SQLite database and cover auth, consent, exact prediction binding, deletion and authorization. Migration tests use temporary databases. |
| Database / migrations | SQLAlchemy models and Alembic migrations; tests use isolated in-memory or temporary SQLite databases. Production is configured separately. | User ownership and foreign-key constraints; consent and prediction lineage are persisted server-side. | Backend API and migration suites. No project development or production database is used by these tests. |
| ML governance | FastAPI checks registered model state; ML loader verifies signed provenance and artifact snapshots before deserialization. | Synthetic/unknown models cannot generate individualized student predictions. | ML provenance, tamper, safety-gate and backend prediction tests. |
| Guardian | Android UsageStats/AccessibilityService collects local usage. Foreground sync and the unique periodic Worker both use the main usage repository. | Runtime Usage Access, optional AccessibilityService enablement, explicit device-usage consent, authenticated session, Guardian mode and deletion-pending checks are evaluated at execution time. | JVM tests cover repository and policy gates. Emulator CI covers only the login screen; permission UI, WorkManager execution, Doze, OEM battery policy, reboot and physical background behavior still need a real-device session. |

### API route and payload contract checks

`backend/tests/test_client_api_contracts.py` discovers declared HTTP calls in the
web and Android API interfaces and checks that each method and route is registered
by the FastAPI application. It also pins critical shared route families. This is a
route-level contract check; it does not replace live HTTP, browser, or device E2E
testing and does not infer request-body compatibility from path declarations.

`backend/tests/test_client_payload_contracts.py` inspects FastAPI's generated
OpenAPI schema for auth, consent, survey, lifestyle, prediction, usage, deletion,
and Guardian settings request/response payloads. It also runs an isolated
TestClient journey covering mobile registration/login/refresh, authenticated
access, independent assessment/lifestyle consent, survey and lifestyle record
IDs, the fail-closed prediction response, consented Android aggregate usage,
withdrawal, logout, and deletion/session invalidation. Its test fixture creates
an in-memory SQLite database per test.

Frontend Vitest now asserts the concrete assessment, lifestyle, and
submission-bound prediction request bodies, as well as the registration/login
request shapes. Android JVM tests call the application's actual kotlinx-
serialization `Json` configuration to encode registration, consent, refresh,
logout, and usage payloads, and decode representative backend token and consent
responses. The main Android network module enables `ignoreUnknownKeys`,
`isLenient`, `coerceInputValues`, and `encodeDefaults`; Guardian's separate
Retrofit serializer enables `ignoreUnknownKeys` only. Its default usage `source`
is omitted from JSON, which is compatible with FastAPI's identical
`android_usage_stats` default. Mobile token responses include `email`; Android
token DTOs ignore that extra response field and keep email from the submitted
login/register request or their existing stored session. Guardian's separate
Retrofit serializer is tested through the same helper used to configure it.

### Device usage upload idempotency

The periodic worker rechecks its session, consent, Usage Access, Guardian mode
and deletion gate inside the repository before each pending upload. A stopped
batch leaves unsynced records available for an authorized retry with the same
key. Disposable PostgreSQL CI covers concurrent replays, changed payloads,
user isolation and the 0013 upgrade/downgrade with existing records.

New Android usage rows receive a random UUID before persistence. Every upload
retry of that row reuses its key; Room schema version 3 adds a nullable column
so older local records remain intact. An older pending row receives a key once,
persisted before its next upload. Consent generations still prevent records
created before withdrawal from uploading after re-consent.

Alembic migration `0013_device_usage_idempotency` adds a nullable UUID field and
a unique index over `(user_id, idempotency_key)`. Repeating a key and identical
aggregate payload returns the original record ID; reusing it for a different
payload for that user returns HTTP 409. The database uniqueness boundary handles
concurrent requests. Keys are user-scoped, so users do not see or interfere with
each other's records. Older clients that omit the key remain accepted but do
not receive duplicate suppression. The migration preserves existing rows with
`NULL` keys; downgrade drops the key/index without deleting usage records.

The Worker uses the app's Hilt `MindfulAiApi`, encrypted `TokenDataStore`,
`TokenAuthenticator`, and `UsageRepository`; no token is placed in WorkManager
input. `GuardianSyncScheduler` owns one unique six-hour periodic job with a
connected-network constraint and exponential backoff. It schedules only while
the encrypted session, explicit local device-usage consent, Usage Access, and
Guardian mode are active. It cancels that unique job when a required gate closes.
At execution the Worker confirms server consent, drains pending rows before
collecting a fresh snapshot, and rechecks local gates before every upload.
Transient network, HTTP 408/429, and server errors retry up to the existing cap
for a scheduled execution; permanent client errors end that attempt.

If the server accepted an upload but the response was lost, the row remains
pending and a later retry uses the same key to retrieve the original server
record. No development or production database was migrated for this change;
Alembic upgrade, downgrade, and duplicate/concurrency tests use isolated
temporary SQLite databases.

Run it with:

```powershell
python -m pytest backend/tests/test_client_api_contracts.py backend/tests/test_client_payload_contracts.py -q
```

CI reports backend/ML regression, API route/payload contracts, frontend
Vitest/build, Android JVM tests/debug build, Android emulator instrumentation,
and browser E2E as independently visible jobs. Emulator instrumentation proves
only the tests run in that emulator image; it is not evidence of manufacturer-
specific physical behavior. The separate `Browser-to-backend E2E` job runs the
real React app and FastAPI process together in Chromium.

### Real browser-to-backend E2E

The browser suite uses `@playwright/test` and never mocks Axios or backend
responses. Run it from `frontend` with:

```powershell
npm ci
$env:PLAYWRIGHT_BROWSERS_PATH = (Join-Path $PWD ".playwright-browsers")
npx playwright install chromium
npm run test:e2e
```

For shells other than PowerShell, export `PLAYWRIGHT_BROWSERS_PATH` to
`frontend/.playwright-browsers` before installing and running the suite.

On Linux, install the Playwright system dependencies with
`npx playwright install --with-deps chromium`. The launcher creates a unique
`mindful-ai-e2e-*` directory under the operating-system temporary directory for
each run. A Python guard refuses to initialize unless `DATABASE_URL` is a
file-backed SQLite database named `e2e.sqlite3` inside that directory and
`MODEL_DIR` points to its empty model folder. It overrides inherited database,
model, secret, SMTP, and environment settings before importing FastAPI, creates
only that temporary schema, and deletes the temporary directory after stopping
the backend and frontend processes. It does not use Alembic against any existing
database. Prediction tests therefore run with no registered or approved model and
assert the backend's fail-closed response.

Playwright checks real UI navigation and HTTP requests for registration, login,
logout and invalid credentials; assessment-only consent with no lifestyle or
prediction request; consented assessment/lifestyle submission with the exact
returned record IDs in the prediction request; and confirmed data deletion,
old-session rejection, and a controlled backend deletion failure that leaves the
session usable. The failure case installs a trigger only in the isolated E2E
database. Browser traces, screenshots, videos, application logs, and database
files are not uploaded as CI artifacts; generated browser and test output paths
are git-ignored.

Coverage still does not automate every web feature (including journal,
Companion, planner, Guardian settings, counselor workflows, password reset, or
all network interruption states). Browser E2E is separate from unit tests, the
TestClient backend integration journey, API route/payload contracts, and Android
JVM tests. Physical Android permissions, background scheduling, TalkBack, and
device battery behavior still require manual device validation.

## Journey coverage and boundaries

- **Authentication:** registration/login and role checks; refresh rotation/replay
  and concurrency; logout/revocation; Android token/session restoration tests.
- **Consent:** independent purposes, withdrawal, route denial, Companion gates,
  and worker upload rechecks.
- **Assessment:** web tests distinguish assessment-only from lifestyle-authorized
  submissions; backend tests reject missing/foreign IDs and bind predictions to
  exact check-in records. Production-like prediction generation remains closed
  unless the model provenance and governance gate is satisfied.
- **Deletion:** backend deletion removes the authenticated user's personal data
  and invalidates sessions; web and Android tests cover confirmation, server
  failure and device cleanup/recovery behavior.
- **Guardian:** Android unit tests cover consent/deletion gates and upload policy;
  OS-level Usage Access, AccessibilityService, WorkManager and manufacturer power
  management cannot be fully represented by the JVM test suite. See
  [Android device validation](PHASE_6_ANDROID_DEVICE_VALIDATION.md) for the
  emulator evidence and physical-device checklist.
- **Counselor access:** backend tests cover explicit assignment, ownership,
  revocation and role boundaries. The web counselor UI consumes those APIs.

Payload coverage is strongest for the listed critical flows. Dynamic
Guardian-settings and counselor response objects do not yet have strict Pydantic
response models in FastAPI; existing API tests check representative fields, but
there is no shared generated client SDK or exhaustive serialization compatibility
check for every response field. Android does not implement survey, lifestyle,
prediction, journal, planner, or counselor screens, so those client payloads are
verified only for the web/backend path where applicable.

All automated backend data uses test fixtures with in-memory/temporary databases.
Do not point test commands at the local development database or production.

## Manual validation still required

| Check | Level | Evidence needed |
|---|---|---|
| Android Usage Access grant, denial and later revocation | Physical Android device | Verify UI status, local collection behavior, and that no upload occurs without current consent. |
| Guardian AccessibilityService prompt/overlay and user-controlled limits | Physical device | Verify only selected apps are considered, permission revocation stops the behavior, and no private content is captured. |
| WorkManager under Doze, battery restrictions, reboot and force-stop | Physical device / manufacturer matrix | Capture worker state and confirm no duplicate job or upload after consent withdrawal/deletion. |
| Network loss and recovery during refresh, uploads and deletion | Physical device and browser | Confirm failures remain visible, no unauthorized retry occurs, and authorized retry recovers. |
| Assessment and consent navigation with mobile browser keyboard and screen reader | Human accessibility review on mobile browser | Validate focus order, control names, selected states, error announcements and cancellation. |
| TalkBack navigation through authentication, privacy, deletion and Guardian settings | Physical Android device | Verify spoken labels, focus traversal, dialogs and permission instructions. |
| Browser refresh/session restoration and expired refresh session | Browser/manual | Verify the user returns to the correct route without stale protected data. |

No physical-device, emulator, or human accessibility check is claimed as passed
by the automated CI suite.
