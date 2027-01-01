# Fundscope Pro — Product and Technical Architecture

## Product direction (locked)
- Public platform for everyone: individual investors, advisors and research professionals.
- Public launch model with premium financial-terminal design and investor-friendly presentation.
- Complete product ambition covering Indian Mutual Funds and SIF.
- No synthetic/sample financial values presented as real.
- Private user information, portfolios and advisor-client relationships are authenticated and access-controlled.

## Current implementation status
- Implemented in main: AMFI MF/SIF parser and archive-first ingestion foundation, immutable raw archive metadata, effective-dated scheme identifiers and metadata snapshots, linked ingestion quality checks, and rollback/idempotency safeguards.
- Implemented in main: public read-only APIs for scheme search, scheme profiles, NAV history, source register and aggregate data transparency.
- Implemented in main: MF/SIF catalogue, metadata screener, exact-date raw NAV comparison and Data Transparency UI.
- Implemented in code but not yet fully released/validated: email/password authentication, server-side identity and role checks, platform-admin role management, Data Steward review workflow, and the versioned calculation engine. Production Auth configuration, initial administrator bootstrap and end-to-end authorization validation remain outstanding.
- Not yet implemented or not yet licensed/production-ready: verified total-return inputs and benchmark/TRI mapping, private portfolio/watchlist persistence, advisor-client workspaces, licensed holdings/AUM/TER data, and public-launch controls.
- Production Supabase schema is verified at Alembic revision `0014_database_linter_hardening`. The frontend production deployment is READY at main commit `8150ceeb6abde319ef0a99a447c0c2b0d5f0ab19`. Render automatic deployment is disabled; its latest recorded successful backend deployment is commit `f4b8660aee6450e0bafb6aa84315ef8ff9ea8b6d`. The intervening PR #99 changed only the migration workflow, not backend application code. Full `/readyz` and end-to-end production readiness verification remain outstanding.
- Production ingestion remains paused and requires separate explicit authorization.

## System flow
Official/licensed providers -> provider adapters -> immutable private raw archive -> parsing and canonicalisation -> quality checks and reconciliation -> PostgreSQL -> versioned analytics -> FastAPI -> React web application.

## Product surfaces
### Public research
- Home/research overview, MF universe, SIF explorer and screener.
- Fund detail pages, source disclosures, NAV history and official documents.
- Fund comparison, benchmark/TRI context and transparent methodology.
- Public education and glossary content.

### Authenticated investor workspace
- Account, private portfolios, watchlists, alerts and saved comparisons.
- User-owned data is isolated by server-side authorization and database row-level security where exposed through Supabase.
- No portfolio is public by default.

### Advisor and research workspaces
- Advisor-client relationship management and report sharing with explicit permissions.
- Research tools, saved analysis and exportable reports.
- Separate administrative controls for ingestion, data quality and audit operations.
- Role assignment is server-controlled; never trust user-editable profile metadata for authorization.

## Deployment units
- React + TypeScript + Vite web app (Vercel).
- FastAPI stateless API (Render).
- Separate background worker for ingestion and analytics.
- Scheduler for provider-specific refresh cadence, introduced only with monitoring and retry controls.
- Supabase PostgreSQL with migrations, backups and recovery plan.
- Private Supabase Storage for exact raw source payloads.
- Structured logs, error tracking, data-freshness alerts and audit trails.

Start as a modular monolith with separate worker processes. Split services only when scale, reliability or team ownership justifies it.

## Backend modules
- `providers/`: official and licensed source adapters.
- `domain/`: canonical entities, identifiers and business rules.
- `services/`: ingestion, archival, reconciliation, quality and analytics.
- `api/`: versioned routes, request/response schemas and authorization.
- `db/`: models, sessions and Alembic migrations.
- `jobs/`: explicit background tasks and scheduled work.

## Canonical identity
Never identify a scheme by display name alone. Maintain canonical scheme IDs and provider-specific identifiers, including scheme codes and ISINs. Preserve plan, option, strategy, series and effective dates. Do not merge Direct/Regular or Growth/IDCW variants.

## Data lineage and trust
Every observation retains provider, source locator, provider record ID if available, effective date, publication timestamp if available, retrieval timestamp, raw payload reference, parser/methodology version and quality state. Corrections are appended, not silently overwritten.

Trust states: `unverified`, `verified`, `cross_checked`, `discrepancy` and `stale`. `unverified` is the default. `verified` requires validation against the authoritative primary source, including scheme identity, effective date, schema, raw-payload integrity and applicable quality controls. `cross_checked` additionally requires agreement with genuinely independent eligible evidence; syndicated copies do not count. A passing parser or ingestion run alone never promotes an observation to `verified`.

## Analytics architecture
- Pure, versioned calculation functions with unit and regression tests.
- Explicit treatment of cash flows, dividends/distributions, adjusted NAV, annualisation, missing observations and benchmark selection.
- Benchmark comparisons use the appropriate total-return index (TRI) where available and licensed.
- Each result records methodology version, input observation window and calculation timestamp.
- Suppress or qualify outputs when data coverage is insufficient; never fabricate missing periods.

## Security and privacy
- Provider credentials and Supabase service-role/secret keys remain server-side only.
- Public routes expose only intentionally public research data.
- Private portfolios and advisor-client records require authenticated, object-level authorization and database row-level security where applicable.
- Authorization roles are controlled by trusted server-side claims, not user-editable metadata.
- Apply least privilege, rate limits, encryption in transit/at rest, audit logs, backups, secret rotation and dependency controls.
- Keep private storage buckets private; signed access, if later needed, must be short-lived and authorized.
- Verify licensing and redistribution rights before commercial data is displayed.

## Release architecture gates
1. Do not enable live ingestion until archive-before-write, idempotency, transaction boundaries, rollback, duplicate handling, quality checks and auditability are tested.
2. Do not expose portfolio APIs until authentication, ownership checks and RLS policies are tested against cross-user access.
3. Do not launch analytics until formulas and benchmark methodology are documented and tested.
4. Do not market advisory, recommendation, execution or distribution capabilities without specialist legal/regulatory review.
