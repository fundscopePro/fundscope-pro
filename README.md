# Fundscope Pro

Production-oriented financial data intelligence platform for Indian Mutual Funds and Specialised Investment Funds (SIF).

## Data integrity promise

This repository contains **no synthetic financial records or sample NAVs**. The UI starts empty until authentic source data is ingested. Every stored NAV observation records its provider, source URL, effective NAV date, retrieval timestamp, raw source line, and verification status.

## Current implementation status

- React/Vite frontend retained as the initial application shell; default demo financial records removed.
- FastAPI backend scaffold implemented.
- AMFI official Mutual Fund NAV text-file parser and ingestion endpoint implemented.
- PostgreSQL-compatible persistence models implemented (SQLite default for local development).
- AMFI SIF official portal identified, but its download adapter is not yet implemented.
- AMC, Morningstar, Moneycontrol, SIF360 and AdvisorKhoj integrations are not connected. Licensed/permissioned providers require credentials and contractual approval.
- Production authentication, ingestion scheduling, retries, alerting and deployment secrets are still required.

## Run backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://localhost:8000/docs`. Trigger `POST /api/v1/ingestion/amfi/mutual-funds`, then inspect `GET /api/v1/status`, `GET /api/v1/funds` and `GET /api/v1/nav/latest`.

## Run frontend

```bash
npm install
npm run dev
```

## Deployment warning

Do not expose the ingestion endpoint publicly without authentication and rate limiting. Set a managed PostgreSQL `DATABASE_URL` in production. Deploy the backend separately from Vercel frontend hosting. Do not commit API keys, provider credentials, downloaded raw data or `.env` files.

See `docs/DATA_SOURCE_REGISTER.md` for source status, lineage requirements and next actions.
