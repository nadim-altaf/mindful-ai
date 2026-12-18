# API contract

All routes are under `/api`. Access tokens are sent as `Authorization: Bearer <token>`. Refresh tokens are rotated and stored in an HttpOnly cookie in the production frontend design.

| Method | Route | Roles | Purpose |
|---|---|---|---|
| POST | `/auth/register` | Public | Create a student account |
| POST | `/auth/login` | Public | Issue access and refresh tokens |
| POST | `/auth/mobile/login` | Public | Issue JSON access and refresh tokens for native clients |
| POST | `/auth/mobile/refresh` | Public with JSON refresh token | Rotate native-client tokens |
| POST | `/auth/mobile/logout` | Public with JSON refresh token | Revoke native-client refresh token |
| POST | `/auth/token` | Public | OAuth2 form login for Swagger (`username` is the email) |
| POST | `/auth/refresh` | Public with refresh token | Rotate access token |
| POST | `/auth/logout` | Authenticated | Revoke refresh token |
| POST | `/auth/password-reset/request` | Public | Console-stub reset request |
| POST | `/auth/password-reset/confirm` | Public | Confirm reset token |
| GET | `/health` | Public | Liveness |
| GET | `/ready` | Public | Database readiness and whether individualized predictions are enabled |
| POST | `/predict` | Student + active consent | Disabled (`503`) because the embedded model lacks verifiable provenance and governance approval |
| POST | `/consent` | Student | Give versioned consent; no request body |
| DELETE | `/consent` | Student | Withdraw consent |
| DELETE | `/me/data` | Student | Delete the authenticated student's stored wellbeing, journal, lifestyle, planner, focus, usage, consent and related personal records; revoke refresh sessions and active counselor assignments; retain the login account and deletion/audit history; returns `{ "deleted": true }` only after the database transaction commits |
| GET | `/me/privacy` | Student | Return consent state and stored-data controls |
| POST | `/surveys` | Student + consent | Store PHQ-9/GAD-7/lifestyle |
| GET | `/me/history` | Student + consent | Own survey/prediction history |
| GET | `/me/summary` | Student + consent | Latest summary |
| GET | `/me/resources` | Student | Support resources |
| POST | `/me/device-usage` | Student + consent | Store explicitly synced aggregate Android usage |
| GET | `/me/recommendations` | Student + consent | Return personalized non-clinical suggestions |
| POST | `/me/assistant` | Student + consent | Return bounded supportive guidance or urgent support information |
| POST | `/predictions/run` | Student + both assessment and lifestyle consent | Requires `{ "survey_id": <id>, "lifestyle_id": <id> }` from the same check-in submission; loads both records only for the authenticated user and never selects latest records implicitly. Runs only a provenance-verified, governance-approved model; otherwise returns `503` without storing an output. |
| GET | `/counselor/students` | Counselor/admin | Filter pseudonymous students |
| GET | `/counselor/students/{id}` | Counselor/admin | Audited individual view |
| POST | `/counselor/students/{id}/reveal` | Counselor/admin | Audited identity reveal with reason |
| POST | `/counselor/predictions/{id}/notes` | Counselor/admin | Add case note |
| GET | `/counselor/students/{id}/export` | Counselor/admin | Pseudonymous CSV export |
| POST | `/counselor/predictions/{id}/review` | Counselor/admin | Mark reviewed |
| GET | `/counselor/alerts` | Counselor/admin | Alert queue |
| GET | `/counselor/export` | Counselor/admin | Anonymized CSV export |
| GET/PATCH | `/admin/users` | Admin | Manage user status and roles |
| GET | `/admin/audit` | Admin | Filter audit events |
| GET | `/admin/stats` | Admin | Aggregate statistics |
| POST | `/admin/models/register` | Admin | Register only the verified, approved configured bundle |
| GET/PATCH | `/admin/models` | Admin | Model registry and activation |
| POST | `/admin/retention/run` | Admin | Execute configured retention job |

When a future model is approved and explicitly registered/activated against the exact provenance-manifest digest, its response may contain indicator labels, confidence, and SHAP factors. The checked-in model bundle is currently blocked and its stored outputs are hidden from student, counselor, and aggregate reads. New records store the model version; legacy rows without it remain hidden. Self-reported questionnaire scores remain separate. No route performs automatic outreach. Password-reset requests currently store only a hashed token; an approved email delivery integration is still required before production use.

Model approval is accepted only when the manifest has a valid Ed25519 signature from the public key configured by `MODEL_GOVERNANCE_PUBLIC_KEY_PATH`. Configure that PEM file through deployment secrets/configuration outside `MODEL_DIR`; never place the private signing key in the service or model directory. Missing key material or a signature that does not bind the current model version, dataset digest, artifact hashes, intended use, reviewer, and approval record leaves individualized outputs disabled.
