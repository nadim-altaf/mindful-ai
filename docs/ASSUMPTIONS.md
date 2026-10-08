# Assumptions

1. Development and automated tests use Python 3.11-compatible dependencies; the currently available interpreter may differ and must be verified in CI.
2. PostgreSQL is the only production database. SQLite is used only by isolated tests.
3. Synthetic records and labels are used for development and demonstrations only.
4. Public registration creates students. Admins provision counselor/admin access.
5. A safety message is shown immediately in the student interface, while alerts are queued for human counselor review.
6. Refresh tokens use secure HttpOnly cookies; access tokens remain in memory in the TypeScript frontend where possible.
7. Pseudonyms are deterministic per deployment salt so counselor trend views remain joinable without exposing database IDs.
8. Local helpline and campus counselor contacts are configuration values and must be verified before deployment.
9. External validation, calibration, fairness targets, load testing, and clinical/institutional approval are to be verified.
