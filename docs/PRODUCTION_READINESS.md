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
- Render service `fundscope-pro-api` (current connector-verified service ID `srv-dclt9ts0916s73ah3080`) is configured on branch `main`, root directory `backend`, Docker runtime, Free plan, Oregon region, and `autoDeploy: false`. The previously recorded service ID `srv-d6tgr4a4d50c73c5i9t0` no longer resolves in the connected Render account; use the currently listed ID.
- The latest verified live Render deployment is commit `445ab1642737175bf3a39c569f9cf638379a7530` (the older production-readiness/storage preflight change), not the current main head. Current backend changes have not been deployed.
- The production database is in `ap-south-1`; the API currently runs in Oregon. This cross-region placement may add latency and should be reviewed before launch, but must not be changed without a planned deployment/migration window.
- Do not trigger a new API deployment until the required production schema migrations are applied and verified; current code expects schema additions beyond production's last verified revision.
- The Render service has a `CORS_ORIGINS` environment-variable key, but its configured value was not inspected; the production frontend origin is therefore not yet verified as allowed.
- Vercel project `fundscope-pro` is verified in team `fundscopepro` (Hobby plan), linked to `fundscopePro/fundscope-pro`; the verified production alias is `fundscope-pro.vercel.app`. The production deployment is `READY` at commit `0faacb0` (main), while the latest inspected preview is `READY` at `97da090` on `feat/nav-history-visualization`; neither is the current main head.
- The Vercel project currently reports no project environment variables, no password protection, SSO protection enabled for deployments except custom domains, and Web Analytics disabled. The deployed frontend bundle contains the API base URL `https://fundscope-pro-api.onrender.com`; no Vercel secret is required for that compiled public API origin.
- The Vercel Hobby deployment limit was exceeded on 2026-12-25 (`api-deployments-free-per-day`, more than 100 deployments); a new deployment was rejected with a 24-hour retry message. The latest `main` head `4cc96f5` has no Vercel deployment yet. Do not repeatedly retry builds before the limit resets or upgrade without owner approval.
- The Vercel production URL and static assets returned HTTP 200 during read-only inspection; the frontend JavaScript bundle references the Render API origin. The Vercel project showed no runtime errors in the inspected 24-hour window. This does not prove API compatibility or end-to-end functionality.
- GitHub reports the `main` branch as unprotected with no required status checks enforced. Treat this as a launch-hardening gap; branch protection/ruleset changes require repository-owner approval and should be configured before public production releases.
- No production MF or SIF ingestion has been performed or authorized. The manual ingestion workflow must remain unused until separate explicit authorization is granted.
- The public read-only API/UI foundations are merged, but production availability, CORS configuration, database migration state and live data correctness must be verified before public launch.


## Vercel deployment verification (2026-12-25)
- Team: `fundscopepro` (Hobby); project: `fundscope-pro`; linked repository: `fundscopePro/fundscope-pro`.
- Production alias: `https://fundscope-pro.vercel.app` (verified). Current production deployment: `0faacb03906d6b40f18a4a365129e6dd54023d93` (`0faacb0`, `main`).
- Latest inspected preview: `97da0908a50a80910b684f371a54e992240fa6e4` (`feat/nav-history-visualization`). It is not the latest main commit and must not be described as production.
- Current main head: `83268ed885f2a5f76c12a63df41f02766f6f8d25`; no deployment was found for this SHA at inspection time.
- Build/deployment attempts are rate-limited by the Hobby daily deployment cap. Wait for reset; do not upgrade or retry repeatedly without owner approval.
- Frontend bundle points to `https://fundscope-pro-api.onrender.com`. Render deployment and database migration gates remain separate and unresolved.

## Supabase security audit (2026-12-25)
- Read-only inspection confirmed all eight current public application tables have RLS enabled and no policies; all eight were empty at inspection time. The Supabase Security Advisor reports eight informational `rls_enabled_no_policy` findings.
- `anon` and `authenticated` currently have broad table grants (including TRUNCATE), and default privileges for `postgres` and `supabase_admin` grant broad table/sequence/function privileges to those roles. RLS blocks row-level access when no policies exist, but does not govern TRUNCATE. This is a least-privilege hardening gap, not evidence of a confirmed public data disclosure.
- The frontend currently calls FastAPI, not the Supabase Data API. Before adding portfolios, watchlists, or advisor-client data, review and narrow these grants/default privileges, retain RLS, add ownership policies and two-user policy tests. No production security settings were changed. See `docs/SUPABASE_SECURITY_AUDIT.md`.

## PostgreSQL privilege hardening in code (migration 0008)
- Migration file `backend/migrations/versions/0008_restrict_public_schema_access.py` (Alembic revision `0008_public_schema_acl`) was introduced in PR #72 and completed by PR #74, commit `cb3d4ef`. It enables RLS on all current application tables; revokes table, sequence and function privileges from `anon` and `authenticated`; and removes broad default privileges for `postgres` and optional `supabase_admin` object creation.
- Dedicated PostgreSQL 17 CI provisions Supabase-like roles with broad grants, runs the complete migration chain and verifies existing and future table/sequence privileges. Backend, frontend, backend-container and PostgreSQL security CI all passed for PR #72 and the follow-up PUBLIC-function-execution tests in PR #74.
- The migration is code-complete but has NOT been applied to production. The production DB remains at `0003_data_quality_checks`; applying `0004–0008` still requires explicit approval. Public catalogue reads continue through FastAPI, not direct Supabase Data API access.

- Function ACL hardening additionally revokes inherited `PUBLIC EXECUTE` on existing public functions and disables that global default for new functions created by the application migration owner `postgres`. It intentionally leaves global defaults for Supabase-managed `supabase_admin` unchanged; public functions created by that managed role require explicit review.
