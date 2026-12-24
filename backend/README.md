# Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Health endpoint: `http://localhost:8000/health`; API docs: `http://localhost:8000/docs`. PostgreSQL is the intended database. Configure `DATABASE_URL`; never commit production secrets.

## Database migrations

Apply the checked-in schema before starting the API:

```bash
cd backend
alembic upgrade head
```

## Official AMFI NAV feeds

The provider client reads only AMFI's official publications:
- Mutual Funds: `https://portal.amfiindia.com/spages/NAVAll.txt`
- SIF: `https://portal.amfiindia.com/spages/SIF_NAVAll.txt`

The client validates the response header, UTF-8 encoding and maximum payload size. It exposes exact response bytes for raw-first ingestion. Tests use mocked fixtures only; no synthetic financial values are presented as market data.

## Archive backends

`app.providers.archive_factory.build_raw_archive(settings)` selects the storage adapter:
- Development/test: local filesystem archive.
- Production: private Supabase Storage archive. Production fails closed if `SUPABASE_URL` or `SUPABASE_SERVICE_ROLE_KEY` is missing; it never falls back to ephemeral local disk.

Production environment variables (backend only):
- `SUPABASE_URL`: Supabase project URL.
- `SUPABASE_SERVICE_ROLE_KEY`: service-role credential. Keep it in Render secrets only; never expose it to the frontend, source control, logs or chat.
- `RAW_ARCHIVE_BUCKET`: private bucket name, currently `raw-provider-archives`.

Supabase objects are content-addressed at `<provider>/<dataset>/<sha256>.raw`. Duplicate uploads are accepted only after the existing object is downloaded and byte-for-byte integrity checked.

## AMFI ingestion safety

The ingestion service accepts only the configured official AMFI MF and SIF endpoints. It archives the exact response bytes and commits archive metadata before parsing or writing NAV observations. Repeated ingestion is idempotent. A changed NAV for an existing scheme/date is marked as a discrepancy rather than silently overwriting the prior value. New observations remain `unverified` until independent reconciliation exists.

The service is intentionally **not** exposed through a public route or automatic scheduler. Wiring the durable archive adapter does not start ingestion and does not import live NAV data. A separately reviewed operational test and explicit approval are required before the first production feed run.


## Manual production AMFI ingestion

The production workflow is manual-only and requires the explicit `INGEST` confirmation.
It fetches only the official AMFI MF or SIF NAV feed, archives the exact response bytes
to the private `raw-provider-archives` Supabase bucket, and only then parses and writes
NAV observations. It requires the repository Actions secrets `PRODUCTION_DATABASE_URL`,
`SUPABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY`. Keep the service-role key server-side
only. New NAV observations remain `unverified` until independent reconciliation.
Do not run the workflow until the production database is backed up and the secrets
and bucket permissions have been verified.

## Archive backends

`app.providers.archive_factory.build_raw_archive(settings)` selects the storage adapter:
- Development/test: local filesystem archive.
- Production: private Supabase Storage archive. Production fails closed if `SUPABASE_URL` or `SUPABASE_SERVICE_ROLE_KEY` is missing; it never falls back to ephemeral local disk.

Production environment variables (backend only):
- `SUPABASE_URL`: Supabase project URL.
- `SUPABASE_SERVICE_ROLE_KEY`: service-role credential. Keep it in Render secrets only; never expose it to the frontend, source control, logs or chat.
- `RAW_ARCHIVE_BUCKET`: private bucket name, currently `raw-provider-archives`.

Supabase objects are content-addressed at `<provider>/<dataset>/<sha256>.raw`. Duplicate uploads are accepted only after the existing object is downloaded and byte-for-byte integrity checked.

## AMFI ingestion safety

The ingestion service accepts only the configured official AMFI MF and SIF endpoints. It archives the exact response bytes and commits archive metadata before parsing or writing NAV observations. Repeated ingestion is idempotent. A changed NAV for an existing scheme/date is marked as a discrepancy rather than silently overwriting the prior value. New observations remain `unverified` until independent reconciliation exists.

The service is intentionally **not** exposed through a public route or automatic scheduler. Wiring the durable archive adapter does not start ingestion and does not import live NAV data. A separately reviewed operational test and explicit approval are required before the first production feed run.
