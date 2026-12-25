# Fundscope Pro — Phase 0 Product and UX Blueprint

> Status: product-owner approved for the current build direction; future changes remain possible. This document specifies product experience and evidence requirements; it does not authorize data ingestion, paid-provider integration, private-account launch, or regulated services.

## 1. Product promise

Fundscope Pro helps investors, advisors and researchers discover and understand Indian Mutual Funds and SIF through source-attributed data, transparent limitations and reproducible analysis. The interface may be premium and information-dense, but it must remain legible to a first-time investor.

### Experience principles
- Evidence before appearance: every financial figure must resolve to an approved source observation and show its effective date, retrieval time and trust state.
- Progressive disclosure: concise summaries first; methodology, lineage and detailed tables one level deeper.
- No false completeness: unavailable, stale, disputed, unlicensed or unsupported data is labelled explicitly.
- Public/private boundary: public research is accessible without an account; personal portfolios, saved private records and advisor-client workspaces require sign-in and server-side authorization.
- Explain, do not prescribe: educational and research explanations must not imply personalised regulated advice.
- Comparable only when comparable: do not compare unlike products or periods without a clear caveat and methodology.

## 2. Information architecture and navigation

### Public navigation
1. **Overview** — platform status, supported coverage, recently updated datasets and research entry points. Do not show fabricated market snapshots.
2. **Mutual Funds** — searchable scheme universe and category browsing.
3. **SIF Explorer** — SIF discovery with strategy and eligibility context sourced from official disclosures.
4. **Screener** — filter supported schemes using only available, licensed and quality-qualified fields.
5. **Compare** — side-by-side scheme comparison with aligned periods and visible gaps.
6. **Research Lab** — methodology-led performance and risk analysis; unavailable until required data coverage passes.
7. **Data Transparency** — source register, dataset freshness, trust definitions, methodology and known limitations.
8. **Learn** — neutral glossary and educational explainers.

### Authenticated navigation
9. **Portfolio** — user-owned holdings and performance; private by default.
10. **Watchlists** — saved schemes and alerts.
11. **Reports** — user-created/exported research.
12. **Advisor Workspace** — permissioned client relationships and reports; available only after authorization, isolation and regulatory gates pass.
13. **Account & Settings** — identity, sessions, privacy and consent.

Navigation adapts to role and entitlement. Hiding a link is not authorization; every private API operation must independently enforce ownership and role permissions.

## 3. Audience journeys

### A. Public investor
1. Arrives at Overview and understands what datasets are currently supported and when they were refreshed.
2. Opens Mutual Funds or SIF Explorer, searches by scheme name or identifier.
3. Opens a scheme detail page and sees identity, source, effective date, freshness and trust state before interpreting metrics.
4. Reviews NAV history and available documents; missing history is clearly identified.
5. Compares schemes only across supported common periods and methodologies.
6. May create an account to save a watchlist or private portfolio; no private information is required for public browsing.

### B. Authenticated investor
1. Signs in and sees only their own private workspace.
2. Adds holdings manually or imports a supported file only after explicit confirmation and clear privacy disclosure.
3. Reviews holdings with source and valuation timestamps; unsupported cost basis or missing data is not estimated.
4. Saves comparisons/watchlists and manages alert preferences.
5. Can export or delete their own records under documented retention rules.

### C. Financial advisor / distributor
1. Applies for or receives an explicitly provisioned advisor role.
2. Completes any required verification and accepts applicable terms.
3. Creates a client relationship only with appropriate client consent and records the permission scope.
4. Views only clients and records authorized for that advisor.
5. Prepares research reports with source/methodology disclosures and controlled sharing.
6. Client access can be revoked; access and sharing events are audited.
7. Any personalised advice, solicitation, distribution or transaction functionality remains disabled until specialist legal/regulatory approval.

### D. Research professional
1. Uses public discovery and screener to identify a research universe.
2. Opens details and compares schemes with reproducible time windows and methodology versions.
3. Exports supported observations/analysis with attribution and limitations.
4. Can distinguish primary-source verification from independent cross-checking and unresolved discrepancy.

### E. Data operator / administrator
1. Uses a separately permissioned operational interface, not public navigation.
2. Reviews provider status, ingestion runs, archive integrity, quality failures and discrepancies.
3. Can trigger only explicitly approved jobs with confirmation and audit logging.
4. Cannot silently overwrite observations or mark data verified without satisfying defined checks.

## 4. Page-level specifications and acceptance criteria

### Overview
- Show product scope, supported dataset coverage, last successful refresh per dataset and known limitations.
- No hardcoded or synthetic NAV, AUM, returns, rankings or market totals.
- Acceptance: every displayed data point links to an observation or is explicitly labelled as non-financial product metadata.

### Mutual Funds explorer
- Search by canonical scheme name, scheme code and ISIN where available.
- Filters appear only when their underlying field is supported and sufficiently complete.
- Preserve Direct/Regular, Growth/IDCW, plan and option distinctions.
- Acceptance: no scheme is merged by display-name similarity alone; results disclose missing identifiers and ambiguous matches.

### SIF Explorer
- Separate SIF universe and strategy classifications from conventional MF categories.
- Show official disclosure links and sourced eligibility language; do not infer an individual's eligibility.
- Acceptance: no SIF comparison or classification is shown without documented source and methodology.

### Screener
- Initial candidate filters: category/strategy, plan/option, available NAV history coverage and only those additional fields (e.g. AUM, TER, returns, risk) for which licensed verified inputs exist.
- Show active filters, result count, data-as-of date and excluded/missing-field behaviour.
- Acceptance: filters never substitute zero for missing values; ranking is disabled when coverage or methodology is insufficient.

### Scheme detail
- Identity panel: canonical ID, provider identifiers, plan, option, category/strategy and status where sourced.
- Data panel: NAV/history, official documents and any supported metrics.
- Trust panel: source/provider, source locator, effective date, retrieved time, freshness, trust state and discrepancy notes.
- Acceptance: each financial value is traceable; corrected observations retain history; unavailable data is labelled.

### Compare
- Select two or more supported schemes.
- Align dates, periods, plan/option and benchmark methodology; expose non-overlapping periods.
- Acceptance: no apples-to-oranges comparison is silently presented; each metric exposes methodology and input coverage.

### Research Lab
- Candidate analyses: absolute return, CAGR, rolling returns, volatility, Sharpe, beta and max drawdown.
- Benchmark comparison requires the correct licensed TRI and documented mapping.
- Acceptance: calculation version, input window and calculation timestamp are recorded; insufficient inputs suppress or qualify results.

### Data Transparency
- Publish provider/dataset register, licence/use status where disclosable, refresh cadence, last retrieval, quality state and known limitations.
- Explain trust states: primary verified, independently cross-checked, discrepancy, stale and unverified.
- Acceptance: syndicated copies are not described as independent corroboration; no unsupported "verified" badge.

### Portfolio and Watchlists (authenticated)
- User-owned data only; explicit import/save/delete actions and clear privacy notice.
- Acceptance: automated cross-user and cross-tenant authorization tests pass before release.

### Advisor Workspace (restricted)
- Client relationship, consent scope, report sharing, revocation and audit history.
- Acceptance: isolation tests, consent workflow, role provisioning and regulatory review pass before enablement.

## 5. Feature-to-data-source and evidence matrix

| Feature / field | Required evidence | Candidate source from current register | Gate / current state |
|---|---|---|---|
| MF scheme identity and NAV | Official scheme identifiers, dated NAV observations, retained source payload | AMFI | Parser foundation exists; production ingestion remains paused pending separate approval and acceptance suite |
| SIF scheme identity and NAV | Official SIF identifiers, dated NAV observations and disclosure context | AMFI SIF feed; official AMC disclosures | No SIF ingestion until MF pipeline passes its acceptance suite |
| Scheme documents and factsheets | Official publication URL, publication/effective date and retrieval metadata | AMC official sources | Not integrated; verify terms and format |
| AUM and TER | Dated official disclosure or valid licensed feed | AMC official sources; licensed provider | Not integrated; licensing and history required |
| Benchmarks / TRI | Correct index identity, dated TRI observations and permitted use | NSE/BSE or licensed index provider | Not integrated; licence and mapping required |
| Holdings | Dated portfolio disclosure, security identifiers and source lineage | AMC official sources; licensed provider | Not integrated; verify availability, terms and reconciliation |
| Returns and risk metrics | Valid NAV/distribution history, benchmark mapping and versioned formulas | Derived only from approved source observations | Not launchable until data coverage and analytics tests pass |
| SIF strategy / eligibility context | Official offer documents and current regulatory/disclosure text | AMC/SIF official disclosures; SEBI material | Manual source review required; no eligibility inference |
| Advisor/client records | Explicit consent, verified role, access scope and audit trail | First-party account/workspace records | Design only; authentication, authorization and legal gates required |
| AI explanations | Underlying approved observations, citations, methodology and uncertainty | Fundscope Pro evidence store | Disabled until source grounding and evaluation gates pass |

Secondary sites such as Moneycontrol, SIF360 and AdvisorKhoj may inform competitive research only; they are not approved ingestion sources. Any secondary data use requires independent provenance, permission and documented methodology.

## 6. Shared design system and responsive behaviour

### Visual direction
- Premium financial-terminal visual language: disciplined grid, dense but orderly tables, strong numeric alignment, restrained accent colour and clear status indicators.
- Investor-friendly hierarchy: plain-language labels, concise explanations, glossary links and progressive disclosure.
- Use typography and spacing to distinguish headline metrics, context and raw data; never use colour alone to communicate risk or trust.
- Charts require units, date range, source/methodology context and accessible text/table alternatives.

### Core components
- Global header and role-aware navigation.
- Search with identifier-aware results.
- Data freshness / trust-state indicator.
- Metric tile with as-of date and methodology disclosure.
- Sortable/filterable data table with missing-value states.
- Time-series chart with accessible tabular alternative.
- Source and methodology disclosure panel.
- Empty, loading, stale, error, disputed and unavailable states.
- Confirmation and audit feedback for sensitive actions.

### Responsive rules
- Desktop: full research workspace, multi-column detail layouts and comparison tables.
- Tablet: collapsible navigation, reduced table columns with clear horizontal access.
- Mobile: single-column summaries, filters in a drawer, charts with readable labels and tables converted to focused cards or controlled horizontal scrolling.
- Acceptance: keyboard navigation, visible focus, semantic headings, sufficient contrast, screen-reader labels and no critical workflow dependent on hover.

## 7. Release and approval gates

Phase 0 is complete only when the product owner approves:
- This sitemap and role-specific journeys.
- Public/private page boundaries and authorization expectations.
- Page specifications and unavailable-data behaviour.
- Feature-to-source matrix, licensing gaps and freshness expectations.
- Responsive design principles and acceptance criteria.

This blueprint does **not** approve MF or SIF ingestion. Before any ingestion approval, separately review and test archive-before-write, transaction boundaries, idempotency, duplicate handling, rollback/partial failure, source attribution, parser fixtures and data-quality checks. MF and SIF ingestion remain disabled until explicit authorization is recorded.

## 8. Open decisions intentionally deferred

- Final monetisation and premium entitlements.
- Exact refresh SLAs per provider and dataset.
- Specific licensed provider contracts and redistribution rights.
- Final authentication provider and advisor verification process.
- Portfolio import formats and retention/deletion policy.
- Whether reports are downloadable, shareable or both, and their access controls.
- Any regulated advice, distribution, execution or transaction capabilities.

These decisions require evidence, product-owner approval or specialist review; this document does not assume answers.
