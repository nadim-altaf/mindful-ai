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

Run the CI backend/ML, frontend, Android and browser checks on the release commit. Build the images in an environment with Docker and verify readiness against a disposable PostgreSQL instance. Confirm TLS, cookie behavior, backups and restore, local support contacts, SMTP delivery and device accessibility with authorized operators. CI and local tests do not establish institutional approval or production availability.
