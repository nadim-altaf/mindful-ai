# Testing and verification

## Student privacy and accessibility

Web tests cover deletion confirmation, cancellation, server/network failure,
session handling, native questionnaire keyboard interaction and assessment-only
submission. Android unit tests cover feature descriptions and navigation
expectations. Run browser-to-backend tests with `npm run test:e2e` from
`frontend` against the isolated test environment.

Physical validation remains necessary for Android TalkBack, system permissions,
Guardian background behavior and deletion cleanup on a device. Also check
questionnaire navigation and focus visibility with a keyboard and screen reader
in a browser. Unit and browser tests do not establish physical-device behavior.

## Automated checks

| Area | Command | Current result |
|---|---|---|
| ML and backend | `python -m pytest ml/tests backend/tests -q` | Run in the current environment; report the observed result |
| Frontend | `cd frontend; npm.cmd run test` | 1 passed |
| Frontend build | `cd frontend; npm.cmd run build` | Passed |
| Alembic | `cd backend; alembic upgrade head` | Passed on SQLite |
| Docker | `docker compose up --build` | To be verified: Docker unavailable in the development environment |

## Manual acceptance

Verify consent gating, withdrawal, deletion, safety message display, counselor review, audit events, pseudonymous analytics, and admin role restrictions in an institution-approved environment.
