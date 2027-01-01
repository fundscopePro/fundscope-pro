# Fundscope Pro — Implementation Roadmap

## Locked product decisions
- Access: everyone (public investors, advisors and research professionals).
- Launch model: public website.
- Design: premium financial-terminal visual language with an approachable investor experience.
- Ambition: complete production-grade platform; no shortcuts that compromise data trust or security.
- Product: Indian Mutual Funds and SIF.
- Data: authentic, licensed, source-attributed and quality-checked only.
- **Production MF/SIF ingestion remains paused until separate explicit user authorization.**

## Current verified baseline (updated 2027-01-01)
- React + TypeScript + Vite frontend and FastAPI backend foundations are in the repository's main branch.
- Read-only APIs are implemented for paginated scheme search, scheme profiles, effective-dated identifiers/metadata, NAV history, source registry and data-transparency overview.
- Public UI is connected in code for the live research overview, Mutual Funds, SIF Explorer, metadata Screener, exact-date NAV Compare, methodology-first Research Lab, searchable Learn Center and Data Transparency. Global search matches scheme names, provider codes and effective-dated identifiers such as ISIN. NAV history can expose a raw archive SHA-256 and byte size without exposing private storage keys. These screens have loading, empty and error states and do not fabricate financial values.
- The Render API service `fundscope-pro-api` is connector-verified as service `srv-dclt9ts0916s73ah3080`, branch `main`, root `backend`, Docker runtime, Free plan, Oregon region, with `autoDeploy=false`. Its latest recorded live deployment `dep-dcqk38ei0phs73btqq50` is commit `f4b8660` (PR #96); build succeeded and its last documented `/health` check returned HTTP 200. The later PR #99 changed only the migration workflow, so the deployed backend application has not been superseded by backend code changes in that PR. The API runs in Oregon while production Supabase Postgres is in `ap-south-1`; region alignment needs a planned review. Vercel production alias `fundscope-pro.vercel.app` is READY at main commit `8150ceeb6abde319ef0a99a447c0c2b0d5f0ab19`. Vercel SSO protection remains enabled for non-custom domains, so the app is not yet publicly accessible through its Vercel-hosted aliases. Vercel's Hobby daily deployment cap was exceeded on 2026-12-26; PR #84/#85 preview builds were rejected with `api-deployments-free-per-day`. GitHub CI remains independent and passed. Vercel project public Supabase URL and publishable key are configured for Production, Preview and Development; no server secret is exposed to the browser.
- PostgreSQL privilege hardening migration `0008_public_schema_acl`, NAV reconciliation ledger migration `0009_nav_reconciliation_ledger`, server-owned platform role event migration `0010_platform_role_events`, scheme metadata hardening migration `0011_scheme_metadata_hardening`, and NAV evidence TRUNCATE protection migration `0013_nav_evidence_truncate` are merged and PostgreSQL 17 CI-tested; these migrations are now applied in production. The live Alembic revision is `0014_database_linter_hardening` (verified from production after successful migration workflow run `53110533688` on 2027-01-01).
- Supabase PostgreSQL production schema was independently verified at Alembic revision `0014_database_linter_hardening` after migration workflow run `53110533688` completed successfully on 2027-01-01. Migrations `0004`–`0014` are merged and pass CI, including legacy archive-link backfill, append-only NAV source evidence, reconciliation history, server-owned role events, RLS/immutability hardening for scheme metadata history, duplicate-index cleanup, NAV evidence TRUNCATE protection, fixed trigger-function search path and an index on `nav_source_observations.ingestion_run_id`; all are applied in production. The encrypted production logical backup workflow succeeded on 2026-12-30 (run `52761574272`, artifact `18244139495`); the owner confirmed download and retention of the encrypted artifact and checksum sidecar, with the passphrase stored separately. A separate isolated restore drill remains outstanding.
- Private Supabase Storage bucket and archive adapter are configured; the non-writing production connectivity preflight previously passed.
- Official AMFI MF and SIF feed parsing/client foundation and manual-only production ingestion workflow exist.
- Automated safeguards cover archive-before-write, checksum/size verification, rollback, duplicate rejection, backdated metadata/ISIN handling, idempotent archive replay, persisted per-run quality checks, immutable NAV source evidence, AMFI candidate capture, discrepancy case creation/reopening, and PostgreSQL-enforced evidence/event immutability. The Data Steward workflow includes protected case listing, evidence inspection, accept/reject decisions, and an immutable reviewer audit trail. Server-owned platform role history, role guards, platform-admin role inspection, grant/revoke APIs, and a role administration console are implemented in code. The initial platform administrator can be created only through a separately confirmed manual production workflow; that workflow has not been run.
- Supabase Auth email/password sign-up, sign-in, sign-out, password recovery, protected identity endpoint, server-owned platform role history, role-protected NAV review APIs, platform-admin-only role inspection and grant/revoke APIs, and a role administration console are implemented in code. Initial admin bootstrap is available only through a separately confirmed manual production workflow; no role can be self-assigned.
- No live MF/SIF NAV ingestion has been performed or approved. Production ingestion remains paused pending separate explicit authorization.
- AMFI MF/SIF usage terms remain under review before public redistribution or commercial use. Licensed third-party provider entitlements, verified total-return inputs/API analytics, portfolio/advisor workspaces, security/regulatory review and launch readiness remain incomplete.

## Delivery phases and acceptance gates

### Phase 0 — Product charter and UX blueprint (approved baseline)

Status: the product owner approved the current charter and UX blueprint for implementation. The blueprint remains changeable through reviewed product decisions. This approval does not authorize ingestion, paid data use or regulated services.
Deliverables:
- Locked product charter and audience/access model.
- Sitemap, navigation, responsive design system and premium visual direction.
- User journeys for public investor, authenticated investor, advisor and research/admin roles.
- Page-level specifications and acceptance criteria.
- Feature-to-data-source matrix showing required evidence, licensing and freshness.
Acceptance:
- Product scope, public/private boundaries and page specifications reviewed and approved.
- No production ingestion during this phase.

### Phase 1 — Data foundation and controlled MF validation (foundation implemented; production validation gated)

Status: automated safety coverage for parser compatibility, MF/SIF separation, idempotency, duplicate rejection, India-local future-date validation, archive integrity, archive-outage auditability, backdated-feed handling, historical replay and mid-transaction rollback is implemented and passing CI. Per-run quality checks are linked to ingestion attempts. Migration `0009_nav_reconciliation_ledger` and ingestion integration capture immutable source candidates after archive verification, link canonical NAV rows to their exact evidence, and create/reopen discrepancy cases with idempotent events. Migration `0010_platform_role_events` stores immutable server-owned role grant/revoke events. The authenticated reviewer APIs and UI are implemented in code. These tests use controlled fixtures and do not establish live production feed correctness. Production database migrations through revision `0014_database_linter_hardening` are applied and verified.

Remaining gate: verify `/readyz`, CORS origin configuration, Supabase Auth settings and role-protected endpoints; bootstrap the first verified platform administrator; complete the restore drill and source permissions review; then obtain separate explicit authorization before any first MF production ingestion. No production feed fetch or financial database write has been performed.

Deliverables:
- Review ingestion transaction boundaries, archive-before-write guarantee, idempotency, duplicate behavior and rollback.
- Validate official AMFI feed parser against current and legacy formats.
- Controlled first MF ingestion only after explicit user approval.
- Record raw source payload, retrieval time, effective date, parser version and quality checks.
- Reconcile scheme identity and NAV values; expose discrepancies rather than overwrite.
Acceptance:
- Repeat run is idempotent.
- Archive integrity is verified.
- Database rollback and partial-failure behavior are tested.
- No SIF ingestion until MF pipeline passes its acceptance suite.
- All new observations retain honest trust status.

### Phase 2 — Public research data APIs and MF universe (read-only foundation implemented; deployment/data pending)

Status: main contains paginated scheme search, scheme profiles, identifier/metadata history, NAV history with provenance, source registry and a transparency overview. Production schema migrations through `0014_database_linter_hardening` are verified; Render's deployment of the latest backend commit remains pending because automatic deployment is disabled. No live scheme records are available until separately approved ingestion.

Deliverables:
- Searchable MF scheme universe and canonical identifiers.
- NAV history, scheme metadata, official documents and data freshness.
- Public API contracts, pagination, filtering, caching and rate limits.
Acceptance:
- Every displayed metric has provenance and freshness.
- Stale, missing, disputed and unverified values are visibly differentiated.

### Phase 3 — Premium public frontend (first research workspaces implemented; deployment/data pending)

Status: the main branch contains an API-backed research overview, Mutual Funds/SIF catalogue and details, global name/code/ISIN search, metadata screener, exact-date NAV observation comparison, methodology-first Research Lab, searchable Learn Center and Data Transparency dashboard. These are not a complete product: licensed data, published performance analytics, detailed portfolio dashboards, alerts, accessibility review and production launch remain outstanding.

Deliverables:
- Responsive homepage and research overview.
- MF explorer, SIF explorer shell, fund screener and fund detail pages.
- Comparison workbench, charts, tables, filters, watchlists entry points and transparent source panels.
- Accessible desktop/tablet/mobile layouts and loading/empty/error states.
Acceptance:
- No hardcoded financial sample data in production views.
- Every page is connected to real API responses or clearly labelled as unavailable/not yet supported.
- Usability, accessibility and performance checks pass.

### Phase 4 — Research and analytics engine (pure calculation foundation implemented; verified inputs and API publication pending)

Status: main contains a side-effect-free, versioned calculation module for CAGR, simple returns, fixed-observation rolling returns, annualised volatility, Sharpe ratio, beta and maximum drawdown. Regression tests cover known answers, invalid values, duplicate dates, explicit annualisation frequency and exact date alignment. The functions require explicitly named distribution-adjusted total-return index inputs; they are not wired to raw NAV, production data or public API routes. Methodology is documented in `docs/ANALYTICS_METHODOLOGY.md`.

Remaining gate: source and license distribution-adjusted total-return inputs, benchmark TRI and a documented risk-free rate series; validate coverage and methodology before publishing numerical analytics.

Deliverables:
- Integrate verified distribution-adjusted total-return inputs with full source lineage.
- Correct benchmark/TRI mapping and dividend/distribution treatment.
- Integrate a documented risk-free rate series and frequency conventions.
- Expose analytics through read-only APIs only after data coverage and trust gates pass.
- Absolute returns, CAGR, rolling returns, volatility, Sharpe, beta and drawdown.
- Peer/category comparisons, portfolio exposure and fee/expense analytics where verified inputs exist.
Acceptance:
- Documented formulas, methodology versions, known test cases and regression tests (pure engine baseline complete).
- Suppress results when observation coverage or licensed inputs are insufficient.
- Every published result carries its input window, source lineage, trust state, methodology version and annualisation convention.

### Phase 5 — SIF intelligence (catalogue shell only; data and strategy research pending)
Deliverables:
- SIF strategy and scheme universe, official disclosures, NAV/performance history and strategy-specific classifications.
- SIF comparison and risk presentation that respects structural differences from conventional mutual funds.
Acceptance:
- Official-source coverage and legal/product eligibility language reviewed.
- No unsupported cross-product comparisons.

### Phase 6 — Authenticated investor workspace
Status: email/password authentication, protected identity verification, server-owned platform role history, role guards, platform-admin role administration and the Data Steward workspace are implemented in code. Production database migrations through `0014_database_linter_hardening` are applied; authentication configuration, initial admin bootstrap and full end-to-end role validation remain pending. Private portfolio and advisor features remain gated on tenant/object ownership and authorization.
Deliverables:
- Secure sign-in, user profile, private portfolios, watchlists, saved comparisons and alerts.
- Portfolio imports only through explicit user action and secure handling.
Acceptance:
- Object-level authorization and RLS tests prove users cannot access another user's records.
- Sensitive data is private by default.

### Phase 7 — Advisor and research workspaces
Deliverables:
- Advisor-client relationship model, permissioned client portfolios, report builder and sharing controls.
- Research workspace, saved analysis and audit trails.
Acceptance:
- Tenant/client isolation, explicit sharing consent and audit logging pass security tests.
- Regulatory boundaries are reviewed before any advice/distribution functionality.

### Phase 8 — Licensed provider expansion and intelligence
Deliverables:
- Provider onboarding for eligible licensed sources (e.g. Morningstar or other providers only under valid contracts).
- Holdings, AUM, TER, benchmarks, corporate actions and additional datasets as licensed and verified.
- AI-assisted explanations and research summaries grounded in platform observations.
Acceptance:
- Contractual rights, attribution, storage and redistribution rules documented per dataset.
- AI outputs cite underlying observations and disclose uncertainty; no invented facts or personalised regulated advice.

### Phase 9 — Production hardening and public launch
Deliverables:
- Security review, dependency/supply-chain checks, penetration testing and privacy review.
- Backups and restore drills, observability, alerting, incident runbooks and capacity/load testing.
- Legal/regulatory review, terms, privacy policy, disclaimers and support process.
- Production deployment, release checklist and rollback plan.
Acceptance:
- No critical/high unresolved security issues.
- Data licensing and operational responsibilities are documented.
- SLOs, freshness targets and incident response are agreed.
- Launch approval is explicit.

## Product navigation target
1. Home
2. Mutual Funds
3. SIF Explorer
4. Screener
5. Compare
6. Research Lab
7. Portfolio
8. Watchlists
9. Reports
10. Advisor Workspace
11. Data Transparency
12. Account / Settings

Navigation must adapt by role; private workspaces are not public pages.

## Non-negotiable product principles
- No fabricated or synthetic financial values presented as actual market data.
- Source, effective date, retrieval time, freshness and trust state accompany financial observations.
- No unauthorised scraping or redistribution of third-party datasets.
- Never describe Fundscope Pro as superior to competitors without measurable, independently tested evidence.
- Premium design must not obscure data limitations or risk.
- Build in small reviewable pull requests; run CI and relevant tests before merge.
- Keep MF ingestion paused until Phase 0 blueprint approval and explicit ingestion authorization.
