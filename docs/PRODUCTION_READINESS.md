# Production readiness safeguards

- `/health` is a liveness probe and confirms only that the API process responds.
- `/readyz` executes `SELECT 1` against the configured database and returns HTTP 503 when the database is unavailable.
- `APP_ENV=production` requires a PostgreSQL URL. SQLite remains available for local development and tests only.
- A successful readiness probe does not prove that migrations are current, object storage is configured, provider licences are available, or ingestion is safe to enable.
- Before production rollout: provision managed PostgreSQL, durable private object storage, TLS, secret management, backups/PITR, retention policy, access controls, alerting, migration runbook and a rollback plan.
- Never expose provider credentials or raw payload storage publicly. Do not enable scheduled ingestion until all infrastructure controls and provider permissions have been reviewed.

## Verified project state (2026-12-25)
- The production connectivity preflight previously confirmed database and private storage reachability without fetching AMFI data or writing financial records.
- The production database was last verified at Alembic revision `0003_data_quality_checks`. Migrations `0004`, `0005` and `0006` are present in the main branch but have not been verified as applied to production.
- Render service configuration has `autoDeploy: false`; merge to GitHub main does not by itself prove the latest API code is deployed.
- The latest Vercel deployment of the public frontend has not been independently verified.
- No production MF or SIF ingestion has been performed or authorized. The manual ingestion workflow must remain unused until separate explicit authorization is granted.
- The public read-only API/UI foundations are merged, but production availability, CORS configuration, database migration state and live data correctness must be verified before public launch.

