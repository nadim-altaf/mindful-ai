# Phase 6 Milestone 1: Integration Testing Foundation

## Integration map

| Component | Integration boundary | Auth/privacy boundary | Automated coverage |
|---|---|---|---|
| React web | Axios uses `/api`; Vite development proxy / deployment web server forwards to FastAPI. Assessment submit calls `/consent`, `/surveys`, optionally `/lifestyle`, then `/predictions/run` with IDs returned by that submission. | Browser access token plus refresh cookie; per-purpose consent checked in UI and enforced by FastAPI. | Vitest covers consent-gated assessment-only and full submission behavior, exact returned record IDs, navigation and deletion handling. New Python contract tests compare Axios HTTP methods/paths with FastAPI routes. |
| Android | Retrofit `MindfulAiApi` and Guardian Retrofit API use Gradle-configured `BuildConfig.API_BASE_URL` and `api/...` routes. Repository/use-case layer mediates app operations. | Keystore-backed token store/interceptor and refresh coordination; purpose-specific consent and deletion-pending checks gate cloud work. | JVM unit tests cover auth/token refresh, consent, deletion cleanup, usage queue and Guardian upload policies. New Python contract tests compare Retrofit methods/paths with FastAPI routes. |
| FastAPI | `/api` routes expose auth, consent, surveys/lifestyle, predictions, device usage, Companion, planner, counselor and admin operations. | Dependencies verify session/role; handlers enforce ownership, explicit assignments and consent; model registry/provenance gates individualized output. | Isolated TestClient API tests use a per-test in-memory SQLite database and cover auth, consent, exact prediction binding, deletion and authorization. Migration tests use temporary databases. |
| Database / migrations | SQLAlchemy models and Alembic migrations; tests use isolated in-memory or temporary SQLite databases. Production is configured separately. | User ownership and foreign-key constraints; consent and prediction lineage are persisted server-side. | Backend API and migration suites. No project development or production database is used by these tests. |
| ML governance | FastAPI checks registered model state; ML loader verifies signed provenance and artifact snapshots before deserialization. | Synthetic/unknown models cannot generate individualized student predictions. | ML provenance, tamper, safety-gate and backend prediction tests. |
| Guardian | Android UsageStats/AccessibilityService collects local usage and WorkManager synchronizes permitted records to FastAPI. | Runtime Android permissions, explicit device-usage consent, deletion-pending state and upload-time rechecks. | JVM tests cover pure policy/worker upload gates. OS permission behavior and background scheduling need device validation. |

### Client API contract checks

`backend/tests/test_client_api_contracts.py` discovers declared HTTP calls in the
web and Android API interfaces and checks that each method and route is registered
by the FastAPI application. It also pins critical shared route families. This is a
route-level contract check; it does not replace live HTTP, browser, or device E2E
testing and does not infer request-body compatibility from path declarations.

Run it with:

```powershell
python -m pytest backend/tests/test_client_api_contracts.py -q
```

The backend/ML regression suite remains in CI, followed by this separately named
contract integration step. Frontend Vitest and Android JVM tests/build remain
separate CI jobs. There is no configured browser automation runner, Android
emulator, or connected-device job in the current workflow, so no browser/device
E2E result is claimed.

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
  management cannot be fully represented by the JVM test suite.
- **Counselor access:** backend tests cover explicit assignment, ownership,
  revocation and role boundaries. The web counselor UI consumes those APIs.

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
