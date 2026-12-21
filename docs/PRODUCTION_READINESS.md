# Production readiness safeguards

- `/health` is a liveness probe and confirms only that the API process responds.
- `/readyz` executes `SELECT 1` against the configured database and returns HTTP 503 when the database is unavailable.
- `APP_ENV=production` requires a PostgreSQL URL. SQLite remains available for local development and tests only.
- A successful readiness probe does not prove that migrations are current, object storage is configured, provider licences are available, or ingestion is safe to enable.
- Before production rollout: provision managed PostgreSQL, durable private object storage, TLS, secret management, backups/PITR, retention policy, access controls, alerting, migration runbook and a rollback plan.
- Never expose provider credentials or raw payload storage publicly. Do not enable scheduled ingestion until all infrastructure controls and provider permissions have been reviewed.
