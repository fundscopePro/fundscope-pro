# Supabase production security audit

**Inspection date:** 2026-12-25  
**Scope:** Read-only inspection of the production Supabase PostgreSQL project. No SQL writes, grants, policies, migrations, storage operations, or ingestion were performed.

## Verified environment

- Project: `fundscope-pro`, region `ap-south-1`, PostgreSQL 17.12.
- Production Alembic revision: `0003_data_quality_checks`.
- The public schema contains eight application tables: `alembic_version`, `providers`, `fund_schemes`, `scheme_identifiers`, `nav_observations`, `ingestion_runs`, `raw_source_archives`, and `data_quality_checks`.
- All eight tables have RLS enabled. The read-only row-count metadata returned zero rows for each.
- `pg_policies` returned no policies for the public schema. Supabase Security Advisor reports eight `rls_enabled_no_policy` informational findings.
- The React frontend calls the FastAPI service at `https://fundscope-pro-api.onrender.com`; the repository does not currently include the Supabase JavaScript client. The API uses SQLAlchemy with its server-side `DATABASE_URL`.

## Grants and default privileges observed

- `anon` and `authenticated` currently have broad table-level grants on the eight public tables, including SELECT, INSERT, UPDATE, DELETE and TRUNCATE, as well as REFERENCES and TRIGGER.
- RLS is enabled with no policies, so row-level access through the normal Supabase Data API is denied by policy. This is not evidence that rows were publicly readable; the inspected application tables currently contain zero rows.
- Important distinction: PostgreSQL RLS does not filter or prevent TRUNCATE. The presence of a TRUNCATE grant is therefore a least-privilege concern even when no row policies exist. This audit did not attempt a TRUNCATE or other write.
- Default privileges for both `postgres` and `supabase_admin` in `public` currently grant broad table, sequence and function privileges to `anon` and `authenticated`. Newly created objects may inherit those grants unless migrations explicitly change the defaults.
- `anon` and `authenticated` also have USAGE on the `public` schema. A public `rls_auto_enable()` event-trigger function exists as SECURITY DEFINER with `search_path=pg_catalog`; its presence is consistent with automatically enabling RLS on new public tables. No function behavior was changed.

## Interpretation

The current application architecture sends browser requests to FastAPI, not directly to Supabase. The production database tables are therefore not intended to be a browser-facing CRUD API. RLS enabled with no policies currently fails closed for row access, but broad grants and default privileges do not follow least privilege and should not be treated as a finished security configuration.

This finding is not a confirmed public data disclosure. The inspected tables were empty, RLS was enabled, and no direct browser-to-Supabase client is present in the repository. It is a production-hardening issue that must be resolved before user-owned data, portfolios, watchlists, or advisor-client records are introduced.

## Required hardening before authenticated workspaces

1. Confirm the intended access boundary: browsers call FastAPI; direct Data API access to internal provider, ingestion, archive, and quality tables is not allowed.
2. In a reviewed migration, revoke unnecessary table and sequence privileges from `anon` and `authenticated` on internal tables, and set restrictive default privileges for future objects created by the actual migration owner roles.
3. Keep RLS enabled as defense in depth. Do not add permissive public policies to internal ingestion, archive, provider, or quality tables.
4. Use a dedicated least-privilege database role for the API instead of a superuser connection where practical; preserve only the operations the API needs.
5. When user-owned tables are introduced, add per-operation policies with ownership predicates. UPDATE policies must include both `USING` and `WITH CHECK`; `TO authenticated` alone is not authorization.
6. Add database policy tests that prove both allowed and denied behavior for two different users, plus signed-out access. Test grants separately from RLS.
7. Never use user-editable `raw_user_meta_data` for authorization. Keep role/tenant claims in trusted server-controlled metadata, and account for token refresh before relying on updated claims.
8. Keep Supabase service-role/secret keys server-side only. Never place them in Vite variables or browser bundles.

## Implemented code hardening (not yet applied to production)

- Migration file `backend/migrations/versions/0008_restrict_public_schema_access.py` (revision `0008_public_schema_acl`) was introduced in PR #72 and completed in PR #74, including inherited `PUBLIC EXECUTE` hardening. It enables RLS on current application tables, revokes all table/sequence/function privileges from `anon` and `authenticated`, and removes matching default privileges for `postgres` and optional `supabase_admin`.
- A dedicated PostgreSQL 17 CI job provisions Supabase-like roles with broad grants, runs the full migration chain, and verifies current and future table/sequence access. The PostgreSQL security job passed, as did backend, frontend and backend-container checks.
- The migration is merged into GitHub `main` but has not been applied to production. Production database remains at `0003_data_quality_checks`. Applying `0004–0008` requires explicit production-change approval.

## Change gate

Production grants, policies, schema migrations and Auth configuration must be reviewed and explicitly approved before applying to production. Production MF/SIF ingestion remains separately paused. The public catalogue continues to be served by FastAPI.


### Function EXECUTE privilege nuance

PostgreSQL grants EXECUTE on new functions to the pseudo-role `PUBLIC` by default. Revoking only from `anon` and `authenticated` does not remove inherited PUBLIC execution. Migration 0008 therefore revokes PUBLIC execution on existing public-schema functions and changes the global default for functions created by the application migration owner `postgres`. Future application RPCs must receive explicit reviewed grants. The global function defaults for Supabase-managed `supabase_admin` are intentionally not changed because that role may create platform-managed functions outside `public`; any new function it creates in `public` requires separate review.
