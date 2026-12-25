# Fundscope Pro

**A public, premium financial intelligence platform for Indian Mutual Funds and Specialised Investment Funds (SIF).**

Fundscope Pro is designed for individual investors, financial advisors and research professionals. Its product ambition is a complete research and analytics platform built on authentic, licensed and verifiable financial data—not a demo populated with invented values.

## Locked product direction
- **Access:** Public discovery and research for everyone; authenticated, permission-scoped areas for private portfolios, advisor-client relationships and account data.
- **Launch model:** Public website. Monetisation may be introduced later without making private user information public.
- **Design:** Premium financial-terminal experience inspired by professional research terminals, balanced with clear investor-friendly workflows.
- **Scope:** Complete platform covering Mutual Funds and SIF, research, analytics, portfolio monitoring, advisor workflows and data transparency.
- **Data policy:** No synthetic/sample financial values presented as real. Every displayed financial observation must carry provenance, effective date, retrieval time and a quality/trust state.

## Product modules
- Public home and market/research overview.
- Mutual Fund universe, SIF explorer and fund screener.
- Fund detail pages, NAV history, documents and source transparency.
- Fund comparison, benchmark/TRI comparison and risk/performance analytics.
- Portfolio tracking, watchlists, alerts and reports.
- Authenticated investor accounts and private portfolios.
- Advisor workspace with client separation and controlled report sharing.
- Research workspace and data-quality/admin operations.

## Architecture
- Frontend: React + TypeScript + Vite.
- API: Python + FastAPI.
- Persistence: PostgreSQL + SQLAlchemy + Alembic.
- Raw source archive: private Supabase Storage.
- Ingestion: provider adapters, validation/reconciliation and separately controlled background workers.
- Analytics: versioned, tested calculations with explicit methodology.
- Hosting: Vercel frontend, Render API, Supabase PostgreSQL/Storage; additional worker/scheduler infrastructure when operationally required.

See [architecture](docs/ARCHITECTURE.md), [product charter](docs/PRODUCT_CHARTER.md), [implementation roadmap](docs/ROADMAP.md), [data principles](docs/DATA_GOVERNANCE.md) and [source register](docs/DATA_SOURCES.md).

## Development and release principles
1. Build and test foundations before enabling production ingestion.
2. Never silently replace missing, stale or disputed data with estimates.
3. Keep provider credentials and privileged storage keys server-side only.
4. Verify provider licensing and redistribution rights before displaying or monetising third-party data.
5. Separate public research data from authenticated private user data using server-side authorization and database policies.
6. Do not represent research features as regulated investment advice, execution or distribution services without the required legal and regulatory review.

## Local development
Backend instructions: [backend/README.md](backend/README.md)
Frontend: `npm install && npm run dev`

## Current implementation status
Production API, PostgreSQL migrations, private raw-storage connectivity, AMFI MF/SIF parsing and a manual-only ingestion workflow with a non-writing preflight have been implemented and connectivity-tested. **No live NAV ingestion has been approved or performed.** Licensed third-party data entitlements, complete frontend product modules, portfolio/advisor workflows, full analytics and production launch readiness remain future work. See [roadmap](docs/ROADMAP.md) for acceptance gates.
