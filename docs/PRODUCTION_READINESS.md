# Fundscope Pro — Production readiness and release gates

## Current verified state (updated 2026-12-30)

### Application deployments

- **Frontend:** Vercel project `fundscope-pro`, production alias `https://fundscope-pro.vercel.app`, latest verified production deployment `65944c3dc15238817a8ad252b7102881ceea0014` (PR #82, Data Steward workspace frontend), state `READY`.
- **Frontend environment:** `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` are configured for Production, Preview and Development. These are public browser values; no service-role/database secret is configured in Vercel.
- **Vercel build quota:** the Hobby daily deployment limit was exceeded on 2026-12-26. PR #84/#85 preview builds were rejected with `api-deployments-free-per-day`. GitHub Actions CI is independent and passed. Do not repeatedly retry or upgrade without owner approval.
- **Backend:** Render service `fundscope-pro-api`, service ID `srv-dclt9ts0916s73ah3080`, branch `main`, root `backend`, Docker runtime, Free plan, Oregon, `autoDeploy=false`. Latest live deployment remains commit `445ab1642737175bf3a39c569f9cf638379a7530`; current main backend changes are not deployed.
- The production frontend is newer than the backend. The deployed Render API does not yet contain the current Supabase Auth identity, role administration or NAV reconciliation APIs. The frontend must not be treated as a fully working authenticated/reviewer release until the backend is updated.
- The Render service has a `CORS_ORIGINS` variable, but its configured value has not been independently inspected. Confirm that it allows the production Vercel origin before backend release.
- Render is in Oregon while production Supabase Postgres is in `ap-south-1`; review region alignment before launch. Do not change regions without a planned migration/deployment window.

### Production database

- A read-only query on 2026-12-30 reconfirmed production Alembic revision: `0003_data_quality_checks`.
- The Supabase project is on the Free plan, so automatic daily database backups and PITR are not included. An owner-triggered encrypted logical-backup workflow is provided at `.github/workflows/production-db-backup.yml`; see `docs/PRODUCTION_BACKUP_RUNBOOK.md`. It must be run successfully and its artifact retained before production migration.
- The logical-backup workflow exports roles, user-managed schema and data, encrypts the archive, and uploads only the encrypted artifact. It refuses to proceed if Auth users or Storage objects exist because the Supabase CLI dump excludes managed Auth/Storage schemas and object bytes. The 2026-12-30 read-only inventory found 0 Auth users, 0 Storage objects, 1 private bucket (`raw-provider-archives`), and zero rows in the application data tables. Bucket configuration is recorded in the encrypted manifest. The encrypted logical backup workflow succeeded twice on 2026-12-30; run `52761574272` uploaded artifact `fundscope-production-backup-52761574272` (artifact ID `18244139495`) after successful GPG authenticated decryption/archive verification and SHA-256 generation. The owner must still download and retain the artifact and checksum sidecar outside GitHub, and keep the passphrase separately; the artifact expires after 30 days.
- This logical backup is not a complete Supabase project clone or a restore drill; it excludes project settings, Auth provider settings, API keys, Edge Functions, secrets and Storage object bytes. A separate isolated restore drill remains a production-readiness requirement.
- Migrations `0004–0013` are merged in main and pass the repository's SQLite migration tests and PostgreSQL 17 security CI, but **none has been applied to production**.
- The pending migrations include historical scheme/identifier metadata, archive provenance links and backfill, privilege/RLS hardening, immutable NAV source-observation/reconciliation tables with TRUNCATE protection, immutable platform-role events, RLS plus database-enforced immutability for scheme metadata history, and duplicate-index cleanup.
- Do not deploy the current backend before the required production migrations are applied and verified. Do not apply migrations without explicit owner approval.
- Private Supabase Storage bucket `raw-provider-archives` and its archive adapter are configured. A previous non-writing connectivity preflight confirmed database and storage reachability without fetching AMFI data or writing financial records.

### Authentication and access control

- Frontend public Supabase URL and publishable key are configured in Vercel. Render has server-side Supabase project URL and service-role key.
- Supabase Auth dashboard configuration still needs owner verification: Email provider enabled, email confirmation enabled, Site URL set to `https://fundscope-pro.vercel.app`, approved redirect URLs configured for production/local/Vercel previews, and custom SMTP tested before public registration.
- Email/password authentication, backend identity verification, server-owned role events, platform-admin role management, and Data Steward review APIs/UI are implemented in code but not live on the current Render deployment.
- Initial `platform_admin` bootstrap is available only through the manually dispatched GitHub workflow `Bootstrap first platform administrator`, protected by the GitHub `production` environment, exact confirmation phrase, confirmed Supabase Auth user UUID and an auditable reason. It has **not** been run. Migration `0010_platform_role_events` must be applied first.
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
4. **Apply and verify migrations:** manually dispatch the production workflow from `main`, enter `MIGRATE` and `BACKUP VERIFIED` exactly, provide a change reason, and pass the protected `production` environment. The workflow refuses to run unless the current revision is exactly `0003_data_quality_checks`, applies Alembic head `0013_nav_evidence_truncate`, and verifies that exact head afterward.
5. **Backend release:** deploy the current backend to Render only after schema verification; verify CORS, `/health`, `/readyz`, Auth identity endpoint and protected-role endpoints. Confirm that the deployed commit matches main.
6. **Supabase Auth dashboard:** owner verifies Site URL, redirect allow-list, email confirmation and custom SMTP delivery.
7. **Initial administrator bootstrap:** after migrations and backend are ready, owner creates/confirms their Auth account and manually dispatches the one-time first-admin workflow with the exact confirmation phrase and target UUID.
8. **Role administration validation:** assign a Data Steward role through the platform-admin console; test role revocation, final-admin protection, reviewer authorization and immutable audit history.
9. **Controlled reconciliation validation:** use a specifically approved controlled dataset; verify accept/reject, idempotency, archive lineage and that reviewer selection does not automatically mark a value `verified`.
10. **Source permissions and operational readiness:** complete AMFI permissions review, retention policy, alerts, run ownership, incident response and restore drill.
11. **Separate ingestion authorization:** only after the above, obtain a distinct explicit approval for a specific MF or SIF ingestion run. No scheduled ingestion is enabled by default.

## Security audit context

- Production's last verified schema is still revision `0003_data_quality_checks`; the hardening migration `0008_public_schema_acl` is not live. Earlier read-only inspection found RLS enabled without policies on the then-current public application tables, while `anon` and `authenticated` retained broad table/sequence/function grants, including TRUNCATE. This is a least-privilege gap, not proof of a public data disclosure.
- Migration `0008` in main enables RLS, revokes direct client grants, removes unsafe defaults for application-created objects and closes inherited `PUBLIC EXECUTE` on existing and future app-owned public functions. PostgreSQL 17 CI tests verify these controls, but production is not hardened until the migration is applied and independently checked.
- Migrations `0009` and `0010` add immutable NAV evidence/reconciliation history and immutable role-assignment history. Migration `0011` additionally protects the earlier `scheme_metadata_snapshots` table with RLS, revoked client privileges, and update/delete/truncate protection. Their production behavior is not active until migration approval and backend release.
- GitHub main branch protection/ruleset enforcement was last inspected as incomplete. Configure required checks and review protections before public production launch; repository protection changes require owner authorization.
- No production database schema change, financial-data ingestion, or backend release is performed by this readiness document.
