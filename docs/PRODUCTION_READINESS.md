# Fundscope Pro — Production readiness and release gates

## Current verified state (updated 2027-01-02)

### Application deployments

- **Frontend:** Vercel project `fundscope-pro`, production alias `https://fundscope-pro.vercel.app`, latest verified production deployment is READY on main commit `cebe4cc00f0884e2c78bc550f6ca4e39f2b221f1` (PR #103). Build completed successfully. Vercel project SSO protection is enabled for all non-custom domains; current Vercel-hosted domains therefore remain protected. Do not disable protection until the public-launch gate, authentication, source permissions and operational checks are approved.
- **Frontend environment:** `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` are configured for Production, Preview and Development. These are public browser values; no service-role/database secret is configured in Vercel.
- **Vercel build quota:** the Hobby daily deployment limit was exceeded on 2026-12-26. PR #84/#85 preview builds were rejected with `api-deployments-free-per-day`. GitHub Actions CI is independent and passed. Do not repeatedly retry or upgrade without owner approval.
- **Backend:** Render service `fundscope-pro-api`, service ID `srv-dclt9ts0916s73ah3080`, branch `main`, root `backend`, Docker runtime, Free plan, Oregon, `autoDeploy=false`. The latest recorded successful live deployment remains `dep-dcqk38ei0phs73btqq50` on commit `f4b8660aee6450e0bafb6aa84315ef8ff9ea8b6d` (PR #96). Render is configured with `autoDeploy=false`. PR #99 changed only the GitHub Actions migration workflow and contained no backend application changes, so no Render redeploy was required for that PR. The service's last documented `/health` check returned HTTP 200. A fresh HTTP probe was not available during the 2027-01-01 verification.
- Vercel production is READY at main commit `cebe4cc00f0884e2c78bc550f6ca4e39f2b221f1` (verified 2027-01-02). Render's latest recorded backend deployment remains commit `f4b8660aee6450e0bafb6aa84315ef8ff9ea8b6d`; the intervening PR #99 was workflow-only, so this is not evidence of an outdated backend application. The Render health endpoint is a liveness check only. The `/readyz` database + private-storage readiness route still needs an explicit live request/response verification; it is not currently the Render health-check path.
- Render environment key inventory includes `APP_ENV`, `CORS_ORIGINS`, `DATABASE_URL`, `RAW_ARCHIVE_BUCKET`, `SUPABASE_SERVICE_ROLE_KEY` and `SUPABASE_URL`; values were not retrieved. Render `CORS_ORIGINS` was updated to include `https://fundscope-pro.vercel.app`, and the owner confirmed the live `/api/v1/auth/me` identity check works end-to-end on 2027-01-02.
- Render is in Oregon while production Supabase Postgres is in `ap-south-1`; review region alignment before launch. Do not change regions without a planned migration/deployment window.

### Production database

- Production Alembic revision was independently verified on 2027-01-01 as `0014_database_linter_hardening` after successful migration workflow run `53110533688`.
- The Supabase project is on the Free plan, so automatic daily database backups and PITR are not included. An owner-triggered encrypted logical-backup workflow is provided at `.github/workflows/production-db-backup.yml`; see `docs/PRODUCTION_BACKUP_RUNBOOK.md`. It must be run successfully and its artifact retained before production migration.
- The logical-backup workflow exports roles, user-managed schema and data, encrypts the archive, and uploads only the encrypted artifact. It refuses to proceed if Auth users or Storage objects exist because the Supabase CLI dump excludes managed Auth/Storage schemas and object bytes. The 2026-12-30 pre-registration read-only inventory found 0 Auth users, 0 Storage objects, 1 private bucket (`raw-provider-archives`), and zero rows in the application data tables. After the owner created and confirmed the first production Auth account, a fresh read-only inventory on 2027-01-02 found 1 Auth user, 0 Storage objects, and Alembic revision `0014_database_linter_hardening`. The retained encrypted backup predates that account and does not contain it. Bucket configuration is recorded in the encrypted manifest. The encrypted logical backup workflow succeeded twice on 2026-12-30; run `52761574272` uploaded artifact `fundscope-production-backup-52761574272` (artifact ID `18244139495`) after successful GPG authenticated decryption/archive verification and SHA-256 generation. The owner must still download and retain the artifact and checksum sidecar outside GitHub, and keep the passphrase separately; the artifact expires after 30 days.
- This logical backup is not a complete Supabase project clone or a restore drill; it excludes project settings, Auth provider settings, API keys, Edge Functions, secrets and Storage object bytes. A separate isolated restore drill remains a production-readiness requirement.
- Production migration workflow run `53110533688` completed successfully on `main` after PR #99. Its start-revision guard, migration application and final-head verification all passed. A read-only query independently confirmed production Alembic revision `0014_database_linter_hardening`.
- Applied migrations provide historical scheme/identifier metadata, archive provenance links and backfill, privilege/RLS hardening, immutable NAV source-observation/reconciliation tables with TRUNCATE protection, immutable platform-role events, scheme metadata history protections and duplicate-index cleanup.
- The compatible backend is now deployed after schema verification. Future schema changes still require a fresh backup, review and explicit owner approval.
- Private Supabase Storage bucket `raw-provider-archives` and its archive adapter are configured. A previous non-writing connectivity preflight confirmed database and storage reachability without fetching AMFI data or writing financial records.


- Post-migration Supabase issue checks on 2027-01-01 reported no warning- or critical-severity findings. Thirteen INFO-level `rls_enabled_no_policy` notices remain intentional: the browser does not use the Supabase Data API, and `anon`/`authenticated` have no direct table/sequence/function grants; public reads are served by FastAPI. Do not add permissive policies merely to silence the linter. Migration `0014_database_linter_hardening` is applied; it hardens the trigger function search path and adds the `nav_source_observations.ingestion_run_id` index. Twenty-nine unused-index INFO notices remain; reassess after representative query workload exists rather than blindly dropping indexes.

### Authentication and access control

- Frontend public Supabase URL and publishable key are configured in Vercel. Render has server-side Supabase project URL and service-role key.
- The owner has successfully signed in with a confirmed production Auth account. The Site URL and approved redirect allow-list are configured for production, local development and Vercel previews. Custom SMTP delivery still needs to be configured and tested before opening public registration; the built-in sender is rate-limited.
- Email/password authentication and backend identity verification are working end-to-end: the owner confirmed that `GET /api/v1/auth/me` reports the token was verified by the backend against Supabase Auth. Server-owned role events, platform-admin role management, and Data Steward review APIs/UI are present in code. The first administrator role has not yet been bootstrapped.
- Initial `platform_admin` bootstrap is available only through the manually dispatched GitHub workflow `Bootstrap first platform administrator`, protected by the GitHub `production` environment, exact confirmation phrase, confirmed Supabase Auth user UUID and an auditable reason. It has **not** been run. The migration workflow is aligned to revision `0014_database_linter_hardening` by PR #99. Initial administrator bootstrap remains unrun.
- No role can be self-assigned. The final active platform administrator cannot be revoked through the role API.
- Production private portfolios, watchlists and advisor-client records are not released; object/tenant-level authorization and RLS tests remain prerequisites.

### Data and regulatory gates

- No production MF or SIF NAV ingestion has been performed or authorized.
- The manual production ingestion workflow remains unused. Any future ingestion requires separate explicit authorization for the dataset and run.
- AMFI MF/SIF usage terms remain under review. A public feed URL is not proof of redistribution or commercial-use rights.
- Do not publicly display or redistribute financial data until the applicable provider permissions, attribution, retention and licensing terms are documented.
- Verified TRI inputs, benchmark mappings, risk-free-rate data and licensed datasets are still required before publishing full performance/risk analytics.
- Regulatory/legal review is required before personalised investment advice, distribution, transactions or advisor-client services.

## Required release sequence

1. **Owner review:** review migrations `0004–0014`, backup/PITR state, migration rollback plan and source-licensing position.
2. **Production migrations:** migrations `0004–0014` have already been explicitly approved, applied and verified. Any future production schema migration still requires a fresh, complete backup and separate explicit owner approval; a generic “continue” is not authorization.
3. **Backup and restore readiness:** the retained encrypted backup is pre-registration and does not contain the current Auth user. The existing backup workflow intentionally refuses to run while `auth.users` is non-empty. Before any future production migration, implement and verify an Auth-aware backup path. Complete a restore drill in an isolated environment; do not pause or repurpose the older Supabase project to bypass the free-project limit.
4. **Apply and verify migrations:** COMPLETE on 2027-01-01. Run `53110533688` reached and verified `0014_database_linter_hardening`.
5. **Backend release:** frontend main is READY on Vercel and the backend application remains on its last successful Render deployment; PR #99 made no backend code changes. Before public launch, verify `/health`, `/readyz`, `CORS_ORIGINS`, Auth identity and protected-role endpoints end-to-end. Any future backend code release must be manually deployed because Render auto-deploy is disabled.
6. **Supabase Auth:** one confirmed owner account exists and backend identity verification passed on 2027-01-02. Configure and test custom SMTP before enabling public registration.
7. **Initial administrator bootstrap:** PR #97 is merged. The owner already has a confirmed Auth account. The one-time first-admin workflow accepts production Alembic revision `0014_database_linter_hardening`; bootstrap remains a separate owner-triggered action and has not been run.
8. **Role administration validation:** assign a Data Steward role through the platform-admin console; test role revocation, final-admin protection, reviewer authorization and immutable audit history.
9. **Controlled reconciliation validation:** use a specifically approved controlled dataset; verify accept/reject, idempotency, archive lineage and that reviewer selection does not automatically mark a value `verified`.
10. **Source permissions and operational readiness:** complete AMFI permissions review, retention policy, alerts, run ownership, incident response and restore drill.
11. **Separate ingestion authorization:** only after the above, obtain a distinct explicit approval for a specific MF or SIF ingestion run. No scheduled ingestion is enabled by default.

## Security audit context

- Production's verified schema is now revision `0014_database_linter_hardening`. Read-only checks confirmed RLS enabled on all 13 public application tables, no direct table/sequence grants to `anon` or `authenticated`, and no direct function EXECUTE grants to those roles. No public policies are present; API access is intended through FastAPI.
- Migration `0008` is applied. PostgreSQL inspection also confirmed the application owner's public-schema default ACLs no longer grant tables/sequences/functions to `anon` or `authenticated` or PUBLIC function execution.
- Migrations `0009`–`0014` are applied. Immutable UPDATE/DELETE and TRUNCATE guards were verified on NAV source observations, reconciliation events, platform role events and scheme metadata snapshots.
- GitHub main branch protection/ruleset enforcement was last inspected as incomplete. Configure required checks and review protections before public production launch; repository protection changes require owner authorization.
- The production schema migration is complete through revision `0014_database_linter_hardening`. Full end-to-end readiness verification remains outstanding; the latest merged main changes since the last Render release were workflow/documentation-only, not backend application changes. No production MF/SIF ingestion has been performed or authorized.
