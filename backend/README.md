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
# Set DATABASE_URL in .env for your local PostgreSQL instance, or use SQLite locally.
alembic upgrade head
```

Check the current migration revision with `alembic current`. Never run migrations against production until a backup and deployment plan are in place.

## AMFI latest mutual-fund NAV feed

The provider client reads only AMFI's official publications:
- Mutual Funds: `https://portal.amfiindia.com/spages/NAVAll.txt`
- SIF: `https://portal.amfiindia.com/spages/SIF_NAVAll.txt`

`app.providers.amfi_client.fetch_latest_nav_rows()` fetches and parses the MF feed; `fetch_latest_sif_nav_rows()` does the same for SIF. It does not write to the database. The raw publication should be archived with retrieval metadata before production ingestion is enabled. The fetch client rejects oversized, non-UTF-8, and unexpected responses; automated tests use mocked HTTP and do not download sample financial data.


## Raw provider payload archive (phase 2)

The raw archive adapter stores the exact response bytes before parsing, using a SHA-256 content address and an atomic local write. Re-fetching identical bytes is idempotent. Archive metadata is stored separately in the `raw_source_archives` table by the ingestion service in a subsequent step.

The local filesystem adapter is for development and automated tests only. It deliberately refuses to start when `APP_ENV=production`; production ingestion must wait until durable object storage, retention/access controls and credentials are configured. Do not place raw payloads in the Git repository.


## AMFI NAV ingestion service (phase 3)

The ingestion service accepts only the two configured official AMFI endpoints (MF and SIF). The network client exposes the exact response bytes; the ingestion flow archives those bytes and registers their SHA-256 metadata before parsing or writing NAV observations.

Application entry point:
- `ingest_latest_amfi_feed(db, archive_store, fund_type="mutual_fund")`
- `ingest_latest_amfi_feed(db, archive_store, fund_type="sif")`

The caller must supply a SQLAlchemy session and an archive storage adapter. The current `LocalRawArchive` is development/test-only and refuses `APP_ENV=production`. This service is not wired to a public API route or scheduler. Do not run it in production until durable object storage, database credentials, operational monitoring, retention/access controls and a reviewed deployment procedure are configured.

Idempotency: scheme records are keyed by provider + official scheme code; NAV observations are keyed by scheme + effective date + provider. Identical re-ingestion does not duplicate observations. A changed NAV for an already-seen scheme/date is retained as a discrepancy rather than silently overwriting the prior value. New observations remain `unverified` until independent reconciliation is implemented.


## Durable raw payload storage (Supabase Storage)

Production raw-feed archival must use a private, durable object-storage bucket. The
Supabase adapter is implemented in `app.providers.supabase_archive.SupabaseStorageArchive`.
It uploads the exact AMFI response bytes to a content-addressed key:

`<provider>/<dataset>/<sha256>.raw`

A retry that encounters an existing object downloads it and verifies the exact bytes
before treating the operation as idempotent. Uploads use HTTPS and the Supabase
service-role key; that key is a backend secret and must never be placed in frontend
environment variables, source control, logs, or chat.

Before enabling production ingestion:

1. Create a **private** Supabase Storage bucket named `raw-provider-archives`.
2. Configure backend-only Render environment variables:
   - `SUPABASE_URL`: project URL (for example, `https://<project-ref>.supabase.co`).
   - `SUPABASE_SERVICE_ROLE_KEY`: service-role/secret key from Supabase project API settings.
   - `RAW_ARCHIVE_BUCKET`: `raw-provider-archives`.
3. Keep public access disabled. Restrict access to the service role and establish retention, backup and incident-access policies.
4. Test a non-production upload and verify the object is retrievable before enabling any scheduled ingestion.

The adapter is deliberately not wired to a public API route or an automatic scheduler
in this change. Do not enable production ingestion until credentials, private bucket
configuration, retention controls, monitoring and a reviewed operational runbook are
in place. Never paste the service-role key into this chat.
