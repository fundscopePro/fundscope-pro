# Fundscope Pro — Implementation Roadmap

## Locked product decisions
- Access: everyone (public investors, advisors and research professionals).
- Launch model: public website.
- Design: premium financial-terminal visual language with an approachable investor experience.
- Ambition: complete production-grade platform; no shortcuts that compromise data trust or security.
- Product: Indian Mutual Funds and SIF.
- Data: authentic, licensed, source-attributed and quality-checked only.
- **MF ingestion is on hold until the product blueprint and safety gates are agreed.**

## Current verified baseline
- React + TypeScript + Vite frontend foundation exists; complete product experience is not yet delivered.
- FastAPI service is deployed on Render.
- Supabase PostgreSQL schema migrations have been applied.
- Private Supabase Storage bucket and archive adapter are configured.
- Official AMFI MF and SIF feed parsing/client foundation exists.
- Manual-only production ingestion workflow and non-writing database/storage preflight exist.
- Production connectivity preflight has passed.
- No live MF/SIF NAV ingestion has been performed or approved.
- Licensed third-party provider entitlements, complete analytics, portfolio/advisor experiences and launch readiness are not yet complete.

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

### Phase 1 — Data foundation and controlled MF validation (current)

Status: automated safety coverage for parser compatibility, MF/SIF separation, idempotency, duplicate rejection, India-local future-date validation, archive integrity, archive-outage auditability and mid-transaction rollback is implemented and passing CI. These tests use controlled fixtures and do not establish live production feed correctness.

Remaining gate: inspect the manual production ingestion workflow and confirm operational safeguards, then obtain a separate explicit user authorization before any first MF production ingestion. No production feed fetch or financial database write has been performed.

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

### Phase 2 — Public research data APIs and MF universe
Deliverables:
- Searchable MF scheme universe and canonical identifiers.
- NAV history, scheme metadata, official documents and data freshness.
- Public API contracts, pagination, filtering, caching and rate limits.
Acceptance:
- Every displayed metric has provenance and freshness.
- Stale, missing, disputed and unverified values are visibly differentiated.

### Phase 3 — Premium public frontend
Deliverables:
- Responsive homepage and research overview.
- MF explorer, SIF explorer shell, fund screener and fund detail pages.
- Comparison workbench, charts, tables, filters, watchlists entry points and transparent source panels.
- Accessible desktop/tablet/mobile layouts and loading/empty/error states.
Acceptance:
- No hardcoded financial sample data in production views.
- Every page is connected to real API responses or clearly labelled as unavailable/not yet supported.
- Usability, accessibility and performance checks pass.

### Phase 4 — Research and analytics engine
Deliverables:
- Absolute returns, CAGR, rolling returns, volatility, Sharpe, beta and drawdown.
- Correct benchmark/TRI mapping and dividend/distribution treatment.
- Peer/category comparisons, portfolio exposure and fee/expense analytics where verified inputs exist.
Acceptance:
- Documented formulas, methodology versions, known test cases and regression tests.
- Suppress results when observation coverage or licensed inputs are insufficient.

### Phase 5 — SIF intelligence
Deliverables:
- SIF strategy and scheme universe, official disclosures, NAV/performance history and strategy-specific classifications.
- SIF comparison and risk presentation that respects structural differences from conventional mutual funds.
Acceptance:
- Official-source coverage and legal/product eligibility language reviewed.
- No unsupported cross-product comparisons.

### Phase 6 — Authenticated investor workspace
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
