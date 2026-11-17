# QA, Security, and Validation Report

Date: 2026-11-03

## Scope

This report covers the currently implemented consented wellbeing platform,
including the assessment/prediction workflow, wellbeing intelligence endpoint,
journal, Guardian, planner, device-usage synchronization, deletion controls,
and bounded assistant. No new advanced feature is declared complete solely
from this report.

## Executed automated validation

| Test case | Expected result | Actual result | Status | Evidence |
|---|---|---|---|---|
| Complete backend and ML suites | All tests pass | 39 passed, 403 warnings, 12.40s | PASS | `python -m pytest backend\tests ml\tests -q` |
| Frontend unit/component suite | All discovered tests pass | 8 passed in 3 files | PASS | `npm.cmd test -- --run` from `frontend` |
| Frontend production build | Production bundle is generated | Vite build succeeded; chunk-size warning only | PASS | `npm.cmd run build` |
| Student deletion of owned data | Assessments, predictions, alerts, usage, journal, focus, goals, planner and tokens are removed | Regression test passed; account and audit record remain by design | PASS | `test_delete_my_data_removes_all_student_owned_records_and_blocks_sync` |
| Synchronization after deletion | Deleted user cannot upload new usage without renewed consent | Upload returned 403 | PASS | Same deletion regression test |
| Consent enforcement | Protected wellbeing and intelligence routes reject inactive consent | Consent-gated tests passed | PASS | `test_consent_rule_does_not_save_survey`, intelligence endpoint test |
| Crisis language escalation | Crisis phrases receive emergency/professional guidance and no automated outreach | Suicide, death and overdose phrases escalated | PASS | `test_wellbeing_assistant_escalates_common_crisis_phrases` |
| SHAP/model explanation shape | Explanations correspond to model output factors and remain non-clinical | Factors, confidence bounds, caveats and missing-input behavior passed | PASS | `ml\tests\test_ml.py` |
| Intelligence sparse data | One available record is reported without inventing comparisons | Endpoint returned available data with empty comparison trends | PASS | `test_intelligence_endpoint_describes_consent_scoped_patterns` |
| Intelligence limitations | Output states no diagnosis, causation, or future-illness prediction | Limitation text and non-clinical suggestions present | PASS | `ml\tests\test_intelligence.py` |
| Python syntax/whitespace | No syntax errors or whitespace errors | Passed | PASS | `compileall`, `git diff --check` |

## Security and privacy checks

- Student endpoints require authentication and student role.
- Consent is required before storing or analyzing wellbeing/device data.
- Data deletion removes all current student-owned records, including
  `DeviceUsageSummary`, journal entries, focus sessions, planner records,
  predictions, alerts, and authentication reset/refresh tokens.
- Audit records are intentionally retained to preserve accountability.
- Raw Android application details are not part of the backend upload contract;
  Android synchronizes aggregate summaries only.
- Crisis responses explicitly report `automated_outreach: false`.
- Guardian behavior remains user-controlled and reversible; model outputs do
  not automatically enable restrictions.

## Frontend validation status

The existing automated frontend suite validates Guardian timer calculations and
the risk-indicator component. The production build succeeds and the new
intelligence summary renders its loading, error, empty-pattern, and populated
states through the existing summary flow.

The repository does not yet have exhaustive interaction tests for every
dashboard form or network error branch. Those remain outstanding QA work
rather than being treated as passed. Authentication persistence, malformed
session recovery, shell navigation, and protected-route redirects are covered
by the new interaction suite.

## Android and real-device validation

| Test area | Status | Limitation |
|---|---|---|
| UsageStats permission grant/revocation | NOT RUN | No physical device or emulator session was available |
| Permission denial and reauthorization | NOT RUN | Requires Android runtime |
| Accessibility overlay behavior | NOT RUN | Requires Android runtime and enabled service |
| Background sync and battery optimization | NOT RUN | Requires device/WorkManager execution |
| Manufacturer/version compatibility | NOT RUN | Requires a device matrix |
| Android automated tests | NOT RUN | The repository has no `gradlew.bat` and no Android test sources |
| Android compilation | NOT RUN | No Gradle wrapper/toolchain invocation was available |

The Android manifest and source were inspected, but source inspection is not
evidence that UsageStats, overlays, background execution, or restrictions work
on real devices.

## Known limitations and outstanding bugs

1. The ML artifacts were regenerated with the installed dependency versions
   to resolve the previous sklearn `_RemainderColsList` deserialization
   failure. They are trained on synthetic demonstration data and are not
   validated clinical models.
2. Test runs emit dependency deprecation warnings from Starlette, FastAPI,
   python-jose, joblib/NumPy, and sklearn SVC probability calibration. These
   warnings do not currently fail the suite but should be addressed before a
   production release.
3. There is no verified backup/restore or database-encryption integration test
   in this repository.
4. Frontend coverage is not exhaustive for every interactive control.
5. Android real-device behavior remains unverified.
6. Crisis phrase detection is deterministic keyword matching. It has known
   false-positive and false-negative risks and must not be treated as a
   complete crisis classifier.
7. SHAP tests validate explanation structure, finite confidence, input
   robustness, and non-clinical caveats; they do not establish clinical
   validity or causal explanations.

## Completion decision

The current backend/ML and web regression scope is validated by automated
tests. The platform as a whole is **not ready to declare all requested
features complete** because exhaustive frontend interaction coverage,
Android runtime testing, device-matrix testing, backup verification, and
production privacy/encryption validation remain outstanding.
