# Fundscope Pro

Production-oriented financial data intelligence platform for Indian Mutual Funds and Specialised Investment Funds (SIF).

## Data integrity promise

This repository contains **no synthetic financial records or sample NAVs**. The UI starts empty until authentic source data is ingested. Every stored NAV observation records its provider, source URL, effective NAV date, retrieval timestamp, raw source line, and verification status.

## Current implementation status

- React/Vite frontend reads only from the FastAPI backend; no fabricated fallback financial records.
- Vite HTML entrypoint repaired to mount the React application.
- FastAPI backend scaffold and SQLAlchemy persistence models implemented.
- AMFI official Mutual Fund NAV text-file parser and ingestion endpoint implemented.
- CORS allowlist is configurable for local and deployed frontend origins.
- Ingestion endpoint is disabled unless an `INGESTION_API_KEY` is configured and requires the `X-Ingestion-Key` header.
- PostgreSQL-compatible persistence models implemented (SQLite default for local development).
- AMFI SIF official portal identified, but its download adapter is not yet implemented.
- AMC, Morningstar, Moneycontrol, SIF360 and AdvisorKhoj integrations are not connected. Licensed/permissioned providers require credentials and contractual approval.
- Production authentication for user accounts, scheduled ingestion, retries, alerting, migrations and deployment secrets remain to be completed.

## Run backend locally

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

The backend defaults to SQLite locally. Open `http://localhost:8000/docs`. To enable a manual AMFI ingestion run, set a long random `INGESTION_API_KEY` in `backend/.env` and provide it as the `X-Ingestion-Key` request header. Never expose this key in the browser.

## Run frontend locally

```bash
npm install
cp .env.example .env
# Set VITE_API_BASE_URL=http://localhost:8000 in .env
npm run dev
```

## Deployment outline

1. Provision managed PostgreSQL (recommended default: Supabase).
2. Deploy `backend/` as a separate Python service (Render or Railway are suitable starting options).
3. Configure backend `DATABASE_URL`, `CORS_ORIGINS`, and a private `INGESTION_API_KEY`.
4. Deploy the Vite frontend to Vercel and set `VITE_API_BASE_URL` to the backend HTTPS URL.
5. Keep ingestion keys and licensed-provider credentials in backend secret storage only.

The current API does not yet include user authentication, authorization, automated scheduling, or production observability. Do not treat this foundation as production-ready until those controls and integration tests are complete.

See `docs/DATA_SOURCE_REGISTER.md` for source status, lineage requirements and next actions.
