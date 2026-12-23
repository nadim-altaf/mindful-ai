# Deployment and operations runbook

MINDFUL AI is a non-diagnostic decision-support prototype. Obtain institutional approval, privacy and accessibility review, a retention policy, and verified local support resources before any real deployment. Do not seed demo accounts in production.

## Configuration

Use the deployment secret store for `SECRET_KEY`, `PSEUDONYM_SALT`, database credentials and SMTP credentials. Set `ENVIRONMENT=production`, a `postgresql+psycopg://` `DATABASE_URL`, and explicit HTTPS `CORS_ORIGINS`. Supply independent stable signing and pseudonym secrets. URL-encode special characters in database credentials. For Compose, set `POSTGRES_DB`, `POSTGRES_USER` and `POSTGRES_PASSWORD` to match the database URL and use `postgres` as its host. Use TLS at the trusted ingress and restrict database access to the application network.

Configure SMTP host and sender together, with STARTTLS and matching username/password when authentication is needed. Set an HTTPS `PASSWORD_RESET_URL` only for a deployed reset page that supports the token. Without SMTP, reset delivery cannot succeed. Set `MODEL_DIR` and, if applicable, `MODEL_GOVERNANCE_PUBLIC_KEY_PATH` to a readable deployment-managed public key outside the model directory. Mount the key read-only. Missing or invalid governance keeps individualized predictions disabled. Never mount a signing private key.

The Docker build excludes local environment files, databases, signing keys and generated outputs. Runtime secrets are supplied separately. Do not put secrets in build arguments, image layers or command output.

## Start and verify

From the repository root, after securely supplying the environment variables:

```sh
docker compose config --quiet
docker compose build
docker compose up -d postgres
docker compose run --rm mindful-campus-api python -m alembic -c backend/alembic.ini upgrade head
docker compose run --rm mindful-campus-api python -m alembic -c backend/alembic.ini current
docker compose up -d
docker compose ps
```

The migration command writes to the configured database. Verify the target and take a tested backup before running it. Run migrations once per release before starting new replicas. `/api/health` reports process liveness. `/api/ready` requires a reachable database at the current migration head and reports whether individualized predictions are enabled. Container health uses readiness; the service returns 503 until migrations are current. The API also serves the built web assets; the separate web container proxies `/api/` to the API.

## Incident and recovery procedures

- **Not ready:** Check container status, database connectivity and migration revision using `alembic current` and `alembic heads`. Do not reset or stamp the database to bypass a failed migration. Inspect a backup and resolve the migration before restarting.
- **Configuration failure:** Check the environment name, PostgreSQL driver, distinct strong secrets, HTTPS origins and SMTP pairing. Avoid copying values into tickets or logs. Keep secret values stable across replicas and restarts.
- **Model disabled:** Check the deployment-managed public key mount and the approved manifest/artifact hashes. Do not bypass signature verification. Synthetic and unknown-provenance models remain restricted.
- **Service errors:** Application operational events contain fixed event names, route templates and status or reason codes. Access logging is disabled in the API image and web proxy. Check ingress and database logging separately for sensitive-data exposure. Rotate compromised secrets through the approved process and plan for session invalidation.
- **Recovery:** Restore a verified backup into an isolated environment first, validate schema and application behavior, then follow institutional approval for any production restore. Never run demo seeding, destructive Compose volume commands, or tests against production.

## Release checks

For the release-candidate evidence checklist and outstanding external
validation, see [Phase 12 release candidate evidence](PHASE_12_RELEASE_CANDIDATE.md).

### Disposable PostgreSQL verification

The deployment-readiness CI job builds both Compose images and runs
`backend/tests/test_postgres_operations.py` against a fresh PostgreSQL 16
service. The tests create uniquely named databases, migrate them, check
readiness through a connection failure and recovery, exercise a failed upgrade,
and restore a synthetic backup into a second test database. They remove only
the databases they created. The opt-in test is skipped in ordinary test runs.
PostgreSQL's Alembic version column is widened to accommodate the existing
long revision identifiers before upgrades. Run migrations as a role allowed
to alter the version table.

To reproduce, use an isolated local PostgreSQL 16 instance with a dedicated
`mindful_ops_test` database and a test role allowed to create databases.
Install PostgreSQL client tools (`pg_dump` and `pg_restore`) matching the
server major version. Set `DATABASE_URL` to its loopback
`postgresql+psycopg` URL through your local secret mechanism, set
`ENVIRONMENT=test` and `MINDFUL_DISPOSABLE_POSTGRES=1`, then run

```sh
python -m pytest backend/tests/test_postgres_operations.py -q --tb=short
```

Never point this test at a personal or production server. The loopback and
database-name checks provide an additional guard and cannot establish that a
server is disposable. Unset the opt-in flag and URL afterward. The test uses
synthetic records and does not restore over an existing database.

For image checks, securely supply the Compose environment variables described
above, then run `docker compose config --quiet` and `docker compose build`.
Avoid printing expanded Compose configuration because it can contain secrets.
Live ingress, SMTP delivery, institutional backup recovery and physical-device
checks remain separate release activities.

Run the CI backend/ML, frontend, Android and browser checks on the release commit. Build the images in an environment with Docker and verify readiness against a disposable PostgreSQL instance. Confirm TLS, cookie behavior, backups and restore, local support contacts, SMTP delivery and device accessibility with authorized operators. CI and local tests do not establish institutional approval or production availability.
