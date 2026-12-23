# Phase 8 performance and reliability

## Reproduce the synthetic baseline

From the repository root, use the project Python environment with `ENVIRONMENT=test` and `DATABASE_URL=sqlite://`, then run `python -m backend.scripts.benchmark_operations --iterations 30`. This creates an isolated in-memory database, warms up once and measures 30 authenticated summary requests through the ASGI test client. It counts SQL statements and reports median wall time. No student data or external database is used.

On the development machine, before the changes the summary took 10 queries and 7.69 ms median. Afterward it took 7 queries and 7.03 ms median in the same synthetic setup. Query counts are deterministic for this fixture; timings vary and do not establish production throughput.

## Web and Android

The initial shared pages chunk was 37.88 kB (10.58 kB gzip). Separating counselor and admin routes reduced it to 30.62 kB (8.81 kB gzip), with separate 5.12 kB and 2.52 kB chunks. The main entry changed from 324.67 to 324.75 kB. These are Vite build sizes, not measured browser load times. The counselor chart remains lazy loaded. Focus mode now wakes every second only while a session is running, and otherwise schedules the next day boundary.

Guardian already uses unique periodic work with KEEP, bounded transient retries, consent rechecks and stable upload idempotency keys. Existing tests cover these gates. No Android scheduling or permission changes were warranted by the available evidence. Device battery and background behavior still need physical validation.

## Deployment limits

PostgreSQL pool size, overflow and checkout timeout are configurable with `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW` and `DATABASE_POOL_TIMEOUT_SECONDS`. Each process owns its own pool. Budget total connections across replicas and migration workers. The existing SlowAPI limiter is process-local and uses the direct client address. Multiple replicas do not share counters. Configure trusted ingress and a shared rate-limit solution before relying on a global limit; no new service is introduced here.

Transient SQL connection and pool failures return a generic 503 with `Retry-After`, without logging SQL or credentials. Readiness remains migration-aware. Retry writes only with their existing idempotency protections. Measure pool saturation, lock contention, latency and failure recovery against disposable PostgreSQL before sizing production.

Docker builds, live PostgreSQL load testing, production TLS and SMTP, backup recovery, and physical-device battery and accessibility checks remain outstanding. Existing deployment and incident procedures are in [the operations runbook](DEPLOYMENT_RUNBOOK.md).
