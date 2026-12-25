# Production readiness safeguards

- `/health` is a liveness probe and confirms only that the API process responds.
- `/readyz` executes `SELECT 1` against the configured database and returns HTTP 503 when the database is unavailable.
- `APP_ENV=production` requires a PostgreSQL URL. SQLite remains available for local development and tests only.
- A successful readiness probe does not prove that migrations are current, object storage is configured, provider licences are available, or ingestion is safe to enable.
- Before production rollout: provision managed PostgreSQL, durable private object storage, TLS, secret management, backups/PITR, retention policy, access controls, alerting, migration runbook and a rollback plan.
- Never expose provider credentials or raw payload storage publicly. Do not enable scheduled ingestion until all infrastructure controls and provider permissions have been reviewed.

## Verified project state (2026-12-25)
- The production connectivity preflight previously confirmed database and private storage reachability without fetching AMFI data or writing financial records.
- The production database was last verified at Alembic revision `0003_data_quality_checks`. Migrations `0004` through `0007` are present in the main branch; they have passed isolated CI migration tests, including a backfill test for legacy NAV-to-archive links, but have not been verified as applied to production.
- Render service `fundscope-pro-api` is configured on branch `main`, root directory `backend`, Docker runtime, Free plan, Oregon region, and `autoDeploy: false`.
- The latest verified live Render deployment is commit `445ab1642737175bf3a39c569f9cf638379a7530` (the older production-readiness/storage preflight change), not the current main head. Current backend changes have not been deployed.
- The production database is in `ap-south-1`; the API currently runs in Oregon. This cross-region placement may add latency and should be reviewed before launch, but must not be changed without a planned deployment/migration window.
- Do not trigger a new API deployment until the required production schema migrations are applied and verified; current code expects schema additions beyond production's last verified revision.
- The Render service has a `CORS_ORIGINS` environment-variable key, but its configured value was not inspected; the production frontend origin is therefore not yet verified as allowed.
- The latest Vercel deployment of the public frontend has not been independently verified. A Vercel connector is available to connect for deployment inspection; no Vercel account access is currently confirmed.
- No production MF or SIF ingestion has been performed or authorized. The manual ingestion workflow must remain unused until separate explicit authorization is granted.
- The public read-only API/UI foundations are merged, but production availability, CORS configuration, database migration state and live data correctness must be verified before public launch.

