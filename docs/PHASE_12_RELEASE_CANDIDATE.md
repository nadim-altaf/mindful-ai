# Phase 12 release candidate evidence

This is a validation record, not a production approval. Use synthetic accounts
and data only. The integration baseline is `9825d7162b1719a66bd18ba0dedc246f54229717`.
Physical-device and external deployment checks remain open until evidence is
reviewed. Do not close an issue solely because code or emulator tests exist.

## Automated evidence

The following checks ran locally against the integration baseline. All used
synthetic or isolated test data.

| Check | Result |
|---|---|
| Backend and ML pytest | 174 passed, 4 skipped. The PostgreSQL operations tests require an explicit disposable database. |
| Frontend unit tests | 39 passed. Existing React test `act` warnings were emitted. |
| Frontend production build | Passed. |
| Browser-to-backend E2E | 5 passed using a temporary SQLite database. |
| Android unit tests and debug assembly | 94 passed, debug build successful. Gradle reported deprecation warnings. |

The [integration push run](https://github.com/nadim-altaf/mindful-ai/actions/runs/51363884055)
also completed the backend, frontend, browser E2E, Android unit/build, and
disposable PostgreSQL/container jobs successfully. The emulator job was still
running when this evidence was collected. These checks do not establish
production deployment or physical-device behavior.

## Issue review

| Issue | Implementation evidence | Remaining acceptance |
|---|---|---|
| [#3](https://github.com/nadim-altaf/mindful-ai/issues/3) | Model governance in `ml/provenance.py`, `ml/predict.py` and `ml/MODEL_CARD.md`. Synthetic models remain restricted. | Review governance acceptance before closure. No clinical validation is established. |
| [#4](https://github.com/nadim-altaf/mindful-ai/issues/4) | Account deletion endpoint and web/Android deletion flows, with regression tests. | Review the merged flow and local-cleanup evidence before closure. |
| [#5](https://github.com/nadim-altaf/mindful-ai/issues/5) | Android feature copy and `AndroidFeatureAvailabilityTest`. | Review the corrected claims against available screens. |
| [#6](https://github.com/nadim-altaf/mindful-ai/issues/6) | Accessible questionnaire controls and frontend tests. | Human screen-reader and mobile-browser review remains separate. |
| [#7](https://github.com/nadim-altaf/mindful-ai/issues/7) | Assessment-only consent flow and `frontend/src/assessment-consent-flow.test.jsx`. | Review acceptance against the merged consent flow. |
| [#17](https://github.com/nadim-altaf/mindful-ai/issues/17) | Backend client contract tests and Phase 6 integration documentation. | Review contract coverage and acceptance evidence. |
| [#20](https://github.com/nadim-altaf/mindful-ai/issues/20) | Browser-to-backend E2E suite in `frontend/e2e`. | Review hosted E2E evidence before closure. |
| [#22](https://github.com/nadim-altaf/mindful-ai/issues/22) | Guardian unit tests and emulator instrumentation are available. | Physical device permission, lifecycle, battery and deletion checks remain pending. |
| [#24](https://github.com/nadim-altaf/mindful-ai/issues/24) | Guardian authenticated sync and user-scoped usage idempotency merged in PR #31. | Review merged acceptance evidence; physical behavior remains tracked in #22. |

These issues were open at audit time. No issue state was changed. Implementation
evidence does not by itself establish that every issue acceptance criterion has
been met.

## Physical-device evidence

Follow [the Android validation procedure](PHASE_6_ANDROID_DEVICE_VALIDATION.md),
including PD-A through PD-G and the per-case evidence template. Run on a
dedicated physical device with synthetic accounts and an isolated backend.
Emulator instrumentation only establishes the behavior exercised by that test.
No physical-device cases were performed for this audit.

## External deployment checklist

Use the [deployment runbook](DEPLOYMENT_RUNBOOK.md) for configuration and recovery.
The following checks require an authorized deployment owner. All are pending
external validation.

| Area | Prerequisites | Validation | Evidence and blocker |
|---|---|---|---|
| TLS | Trusted ingress, certificate and DNS | Verify HTTPS, certificate chain, HTTP redirect and security headers from an approved client. | Record pass/fail and certificate expiry without secrets. Blocked on deployed ingress. |
| Secrets | Approved secret store and independent strong signing, pseudonym and database secrets | Validate production configuration without printing values. Verify access controls and rotation procedures. | Record validation and owner approval only. Blocked on deployment configuration. |
| SMTP | Authorized SMTP service, STARTTLS and a synthetic test mailbox | Request a reset through the deployed HTTPS flow. Verify delivery and generic failure responses without logging tokens. | Record delivery outcome and redacted errors. Blocked on mail service and authorized mailbox. |
| Backup and restore | Approved encrypted backup storage, retention policy and isolated restore target | Restore a synthetic backup into the isolated target. Check migration revision, row counts and application readiness. | Record restore time and integrity checks, plus recovery objectives. Blocked on backup infrastructure and recovery exercise. |
| Deployment | Approved images and disposable PostgreSQL environment | Build images, run migrations once, check readiness and database failure/recovery. Confirm model restrictions remain enforced. | Record image revision and redacted results. Blocked on target environment validation. |

Never run destructive tests against a production or personal database. Do not
record credentials, student records, raw reset tokens or private messages.
