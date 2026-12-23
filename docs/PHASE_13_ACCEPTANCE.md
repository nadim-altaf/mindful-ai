# Phase 13 acceptance audit

Baseline `6c2ef59738b24bdb9c848a27b54cc18b711af3ea`. Status below refers to
the merged baseline unless a Phase 13 change is explicitly identified. Tests
use synthetic data. No issue was closed by this audit.

The [baseline CI run](https://github.com/nadim-altaf/mindful-ai/actions/runs/51367961345)
passed backend/contracts, frontend/build, browser E2E, Android unit/build,
emulator instrumentation and disposable PostgreSQL/container jobs. The emulator
job is not physical-device or human screen-reader evidence.

## Criterion evidence

| Issue and criterion | Status | Evidence |
|---|---|---|
| [#3](https://github.com/nadim-altaf/mindful-ai/issues/3) — synthetic labels, intended use and validation gate documented | Verified satisfied | `ml/MODEL_CARD.md` describes rule-derived labels, limitations, prohibited uses and future governance. |
| #3 — no diagnostic claims, research labels, safeguards and tests | Verified satisfied | `ml/provenance.py`, `ml/predict.py`, `ml/tests/test_ml.py`, `backend/tests/test_api.py` and `frontend/src/model-governance.test.jsx` cover fail-closed provenance and distinct screening wording. |
| #3 — existing consent, privacy and authorization | Verified satisfied | `backend/tests/test_api.py` covers consent, ownership, counselor assignment and denied unapproved models. |
| [#4](https://github.com/nadim-altaf/mindful-ai/issues/4) — own data, revocation and retained account | Verified satisfied | `backend/app/main.py` delete handler and `backend/tests/test_api.py` deletion tests verify ownership scope, retained identity and invalidated sessions. |
| #4 — confirmation, scope, cancellation, success and failures | Partially satisfied | `frontend/src/GuardianDashboard.jsx`, `frontend/src/data-deletion.test.jsx`, Android `ProfileScreen.kt` and `ProfileConsentWithdrawalTest.kt`. Phase 13 shows errors in the Android confirmation dialog and adds `DataDeletionConfirmationTest.kt`. Review after CI and merge. |
| #4 — no sensitive logging | Verified satisfied | `backend/tests/test_api.py` sensitive validation tests and Android `AppLogger` tests; web deletion uses generic error messages. |
| [#5](https://github.com/nadim-altaf/mindful-ai/issues/5) — accurate copy, unchanged Guardian, no Android assessment transmission | Verified satisfied | `AndroidFeatureCopy.kt`, `AndroidFeatureAvailabilityTest.kt`, `MindfulAiApi.kt` and `GuardianUploadConsentTest.kt`. |
| [#6](https://github.com/nadim-altaf/mindful-ai/issues/6) — grouped labels, selected state, keyboard and visible focus | Verified satisfied | `frontend/src/pages.jsx`, `frontend/src/styles.css`, `frontend/src/assessment-consent-flow.test.jsx` check native radios, group names, selection and keyboard traversal. |
| #6 — screen-reader announcement on an actual browser/assistive technology | Blocked by external/manual validation | Native semantics are automated; human screen-reader review remains pending. |
| #6 — content and consent preserved, no answers logged | Verified satisfied | `frontend/src/assessment-consent-flow.test.jsx` checks scoring, consent and no console/analytics emission. |
| [#7](https://github.com/nadim-altaf/mindful-ai/issues/7) — assessment-only, explanation, no stale prediction or consent loop | Verified satisfied | `frontend/src/pages.jsx` and `frontend/src/assessment-consent-flow.test.jsx` cover separate permissions, withdrawal, results and no additional prompt. |
| [#17](https://github.com/nadim-altaf/mindful-ai/issues/17) — CI route drift and critical payloads | Verified satisfied | `backend/tests/test_client_api_contracts.py`, `backend/tests/test_client_payload_contracts.py`, `.github/workflows/ci.yml`. |
| #17 — independent journeys, documented coverage and isolated tests | Verified satisfied | `docs/PHASE_6_INTEGRATION_TESTING.md`, frontend component tests and Android JVM tests distinguish manual validation. |
| [#20](https://github.com/nadim-altaf/mindful-ai/issues/20) — real browser/API, isolated database and cleanup | Verified satisfied | `frontend/e2e/run.mjs`, `frontend/e2e/database_guard.py`, `frontend/playwright.config.js` enforce temporary SQLite and disable traces, screenshots and video. |
| #20 — journeys, HTTP assertions and independent CI | Verified satisfied | `frontend/e2e/browser-backend.spec.js` tests auth, assessment-only, bound prediction and deletion success/failure; `.github/workflows/ci.yml` runs the job separately. |
| [#24](https://github.com/nadim-altaf/mindful-ai/issues/24) — authenticated worker, private input, gates and cancellation | Verified satisfied | `GuardianSyncWorker.kt`, `GuardianSyncScheduler.kt`, `ConsentAwareCloudAccess.kt`, `GuardianUploadConsentTest.kt`, `UsageRepositoryConsentTest.kt` cover session, consent, permission, mode, deletion and cancellation. |
| #24 — persisted retry key and original row | Verified satisfied | `UsageRepositoryImpl.kt`, `UsageRepositoryConsentTest.kt`, `UsageIdempotencyTest.kt`. |
| #24 — concurrent replay, conflict, isolation and migration preservation | Verified satisfied | `backend/tests/test_api.py`, `backend/tests/test_postgres_operations.py`, `backend/alembic/versions/0013_device_usage_idempotency.py`; PostgreSQL job runs on a disposable service. |
| [#22](https://github.com/nadim-altaf/mindful-ai/issues/22) — repeatable procedure and automated gates | Verified satisfied | `docs/PHASE_6_ANDROID_DEVICE_VALIDATION.md`, `GuardianUploadConsentTest.kt`, `UsageRepositoryConsentTest.kt`. |
| #22 — physical permissions, OEM background behavior, reboot, offline and deletion | Blocked by external/manual validation | PD-A through PD-G remain pending on authorized physical devices. Emulator login tests cannot satisfy these cases. |

## Closure policy

Review CI for the merged implementation before closing satisfied issues.
Keep #4 open until the Phase 13 dialog correction is merged and verified.
Keep #6 open for human screen-reader validation and #22 open for physical
validation. Do not include real usage, credentials or device identifiers in
evidence. External deployment checks remain tracked in
`docs/PHASE_12_RELEASE_CANDIDATE.md`.
