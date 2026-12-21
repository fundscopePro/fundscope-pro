# Fundscope Pro

**Source-verified financial intelligence for Indian Mutual Funds and Specialised Investment Funds (SIF).**

Fundscope Pro is being rebuilt on a clean branch with a data-first architecture. It must never invent or silently substitute financial values. A value is displayed only when its source, effective date, retrieval time and validation state are available.

## Product scope
- Mutual Funds and SIF
- Public investor research, advisor workflows and internal research/admin tools
- Scheme discovery, NAV history, fund comparison, portfolio/fees/risk analytics and source transparency

## Architecture
- Frontend: React + TypeScript + Vite
- API: Python + FastAPI
- Persistence: PostgreSQL + SQLAlchemy + Alembic
- Ingestion: isolated provider adapters and background workers
- Analytics: versioned, tested Python calculations
- Hosting target: Vercel frontend and managed Python API/worker hosting

See [architecture](docs/ARCHITECTURE.md), [data principles](docs/DATA_GOVERNANCE.md) and [source register](docs/DATA_SOURCES.md).

## Local development
Backend instructions: [backend/README.md](backend/README.md)
Frontend: `npm install && npm run dev`

## Current status
This is the clean v1 foundation branch. No production data feed, live NAV ingestion, licensed provider entitlement, hosted database or production deployment is claimed as active yet.
