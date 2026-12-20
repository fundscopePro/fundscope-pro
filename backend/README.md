# Fundscope Pro backend

FastAPI service for source-traceable investment data. The first implemented connector ingests the official AMFI Mutual Fund NAV text download. SIF, AMC and licensed vendor integrations are explicitly not active yet.

## Run locally

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs.

## First ingestion

Call `POST /api/v1/ingestion/amfi/mutual-funds`. This fetches the configured official AMFI text file, parses records, and persists observations. Do not seed sample data. Use `GET /api/v1/status`, `/api/v1/funds`, and `/api/v1/nav/latest` to inspect stored records.

## Production configuration

Set `DATABASE_URL` to managed PostgreSQL and configure `AMFI_MF_NAV_URL`, `REQUEST_TIMEOUT_SECONDS`, and a meaningful `USER_AGENT` with a monitored contact. Protect ingestion endpoints with service authentication before public deployment; add scheduler, rate limiting, retries, metrics and alerting before enabling unattended jobs.
