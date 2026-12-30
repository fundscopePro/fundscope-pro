# Fundscope Pro — Production readiness and release gates

## Current verified state (updated 2026-12-30)

### Application deployments

- **Frontend:** Vercel project `fundscope-pro`, production alias `https://fundscope-pro.vercel.app`, latest verified production deployment is READY on commit `f4b8660aee6450e0bafb6aa84315ef8ff9ea8b6d` (PR #96). Build completed successfully. Vercel project SSO protection is enabled for all non-custom domains; current Vercel-hosted domains therefore remain protected. Do not disable protection until the public-launch gate, authentication, source permissions and operational checks are approved.
- **Frontend environment:** `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` are configured for Production, Preview and Development. These are public browser values; no service-role/database secret is configured in Vercel.
- **Vercel build quota:** the Hobby daily deployment limit was exceeded on 2026-12-26. PR #84/#85 preview builds were rejected with `api-deployments-free-per-day`. GitHub Actions CI is independent and passed. Do not repeatedly retry or upgrade without owner approval.
- **Backend:** Render service `fundscope-pro-api`, service ID `srv-dclt9ts0916s73ah3080`, branch `main`, root `backend`, Docker runtime, Free plan, Oregon, `autoDeploy=false`. Latest verified live deployment is `dep-dcqk38ei0phs73btqq50` on commit `f4b8660aee6450e0bafb6aa84315ef8ff9ea8b6d` (PR #96). Docker build succeeded, the service reported live, and `/health` returned HTTP 200 after rollout.
- Frontend and backend are now deployed from the same main commit. The Render health endpoint is a liveness check only. The `/readyz` database + private-storage readiness route still needs an explicit live request/response verification; it is not currently the Render health-check path.
- Render environment key inventory includes `APP_ENV`, `CORS_ORIGINS`, `DATABASE_URL`, `RAW_ARCHIVE_BUCKET`, `SUPABASE_SERVICE_ROLE_KEY` and `SUPABASE_URL`; values were not retrieved. Owner must verify that `CORS_ORIGINS` allows the intended production frontend origin before public launch.
- Render is in Oregon while production Supabase Postgres is in `ap-south-1`; review region alignment before launch. Do not change regions without a planned migration/deployment window.

### Production database

- Production Alembic revision was independently verified after the successful 2026-12-30 migration run: `0013_nav_evidence_truncate`.
- The Supabase project is on the Free plan, so automatic daily database backups and PITR are not included. An owner-triggered encrypted logical-backup workflow is provided at `.github/workflows/production-db-backup.yml`; see `docs/PRODUCTION_BACKUP_RUNBOOK.md`. It must be run successfully and its artifact retained before production migration.
- The logical-backup workflow exports roles, user-managed schema and data, encrypts the archive, and uploads only the encrypted artifact. It refuses to proceed if Auth users or Storage objects exist because the Supabase CLI dump excludes managed Auth/Storage schemas and object bytes. The 2026-12-30 read-only inventory found 0 Auth users, 0 Storage objects, 1 private bucket (`raw-provider-archives`), and zero rows in the application data tables. Bucket configuration is recorded in the encrypted manifest. The encrypted logical backup workflow succeeded twice on 2026-12-30; run `52761574272` uploaded artifact `fundscope-production-backup-52761574272` (artifact ID `18244139495`) after successful GPG authenticated decryption/archive verification and SHA-256 generation. The owner must still download and retain the artifact and checksum sidecar outside GitHub, and keep the passphrase separately; the artifact expires after 30 days.
- This logical backup is not a complete Supabase project clone or a restore drill; it excludes project settings, Auth provider settings, API keys, Edge Functions, secrets and Storage object bytes. A separate isolated restore drill remains a production-readiness requirement.
- Production migration workflow run `52804003111` completed successfully on `main` after PR #96. Its start-revision guard, migration application and final-head verification all passed. Production now runs Alembic head `0013_nav_evidence_truncate`.
- Applied migrations provide historical scheme/identifier metadata, archive provenance links and backfill, privilege/RLS hardening, immutable NAV source-observation/reconciliation tables with TRUNCATE protection, immutable platform-role events, scheme metadata history protections and duplicate-index cleanup.
- The compatible backend is now deployed after schema verification. Future schema changes still require a fresh backup, review and explicit owner approval.
- Private Supabase Storage bucket `raw-provider-archives` and its archive adapter are configured. A previous non-writing connectivity preflight confirmed database and storage reachability without fetching AMFI data or writing financial records.


- Supabase Advisors on 2026-12-30 reported 13 INFO-level `rls_enabled_no_policy` findings. This is intentional: the browser does not use the Supabase Data API, and `anon`/`authenticated` have no direct table/sequence/function grants; public reads are served by FastAPI. Do not add permissive policies merely to silence the linter. Advisors also identified a mutable `search_path` on `reject_nav_evidence_mutation()` and a missing index on `nav_source_observations.ingestion_run_id`; migration `0014_database_linter_hardening` is proposed to address those two findings. The 31 unused-index notices are expected on empty, not-yet-ingested tables and must be reassessed after representative query workload exists rather than blindly dropped.

### Authentication and access control

- Frontend public Supabase URL and publishable key are configured in Vercel. Render has server-side Supabase project URL and service-role key.
- Supabase Auth dashboard configuration still needs owner verification: Email provider enabled, email confirmation enabled, Site URL set to `https://fundscope-pro.vercel.app`, approved redirect URLs configured for production/local/Vercel previews, and custom SMTP tested before public registration.
- Email/password authentication, backend identity verification, server-owned role events, platform-admin role management, and Data Steward review APIs/UI are deployed in code. Production Auth configuration and a verified first administrator are still outstanding.
- Initial `platform_admin` bootstrap is available only through the manually dispatched GitHub workflow `Bootstrap first platform administrator`, protected by the GitHub `production` environment, exact confirmation phrase, confirmed Supabase Auth user UUID and an auditable reason. It has **not** been run. The workflow's migration guard is being aligned to the live revision `0013_nav_evidence_truncate` in PR #97.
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

1. **Owner review:** review migrations `0004–0013`, backup/PITR state, migration rollback plan and source-licensing position.
2. **Explicit migration authorization:** obtain a clear owner approval to apply production schema migrations `0004–0013`. A generic “continue” is not authorization.
3. **Backup confirmation:** run the owner-triggered `Production database backup` workflow from `main` (after adding the `BACKUP_ENCRYPTION_PASSPHRASE` secret to the GitHub `production` environment), inspect the GitHub Actions summary for the captured revision and successful GPG/SHA-256 verification, download and retain the encrypted artifact plus checksum sidecar, and keep the passphrase separately. Confirm the summary revision matches the live database; no local terminal is required. Follow `docs/PRODUCTION_BACKUP_RUNBOOK.md`.
4. **Apply and verify migrations:** COMPLETE on 2026-12-30. Run `52804003111` reached and verified `0013_nav_evidence_truncate`.
5. **Backend release:** latest main commit is live on Render and `/health` returned HTTP 200. Still verify `CORS_ORIGINS`, `/readyz`, Auth identity and protected-role endpoints end-to-end.
6. **Supabase Auth dashboard:** owner verifies Site URL, redirect allow-list, email confirmation and custom SMTP delivery. Production Auth currently has zero users.
7. **Initial administrator bootstrap:** after PR #97 is merged and Auth configuration is verified, owner creates/confirms their Auth account and manually dispatches the one-time first-admin workflow with the exact confirmation phrase and target UUID.
8. **Role administration validation:** assign a Data Steward role through the platform-admin console; test role revocation, final-admin protection, reviewer authorization and immutable audit history.
9. **Controlled reconciliation validation:** use a specifically approved controlled dataset; verify accept/reject, idempotency, archive lineage and that reviewer selection does not automatically mark a value `verified`.
10. **Source permissions and operational readiness:** complete AMFI permissions review, retention policy, alerts, run ownership, incident response and restore drill.
11. **Separate ingestion authorization:** only after the above, obtain a distinct explicit approval for a specific MF or SIF ingestion run. No scheduled ingestion is enabled by default.

## Security audit context

- Production's verified schema is now revision `0013_nav_evidence_truncate`. Read-only checks confirmed RLS enabled on all 13 public application tables, no direct table/sequence grants to `anon` or `authenticated`, and no direct function EXECUTE grants to those roles. No public policies are present; API access is intended through FastAPI.
- Migration `0008` is applied. PostgreSQL inspection also confirmed the application owner's public-schema default ACLs no longer grant tables/sequences/functions to `anon` or `authenticated` or PUBLIC function execution.
- Migrations `0009`–`0013` are applied. Immutable UPDATE/DELETE and TRUNCATE guards were verified on NAV source observations, reconciliation events, platform role events and scheme metadata snapshots.
- GitHub main branch protection/ruleset enforcement was last inspected as incomplete. Configure required checks and review protections before public production launch; repository protection changes require owner authorization.
- The production schema migration and compatible backend deployment are complete. No production MF/SIF ingestion has been performed or authorized.
