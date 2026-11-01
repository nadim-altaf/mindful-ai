# Testing and verification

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
